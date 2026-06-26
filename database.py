import sqlite3
from datetime import datetime
import os

class Database:
    def __init__(self):
        self.conn = sqlite3.connect('smartdrive.db', check_same_thread=False)
        self.cursor = self.conn.cursor()
        self.create_tables()
    
    def create_tables(self):
        # Users table
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Files table
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS files (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                filename TEXT NOT NULL,
                original_size INTEGER NOT NULL,
                compressed_size INTEGER,
                compression_ratio REAL,
                compression_savings INTEGER,
                compression_method TEXT,
                file_path TEXT NOT NULL,
                file_type TEXT,
                mime_type TEXT,
                uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                downloads INTEGER DEFAULT 0,
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
        ''')
        
        # File sharing permissions (hanya read dan write)
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS file_shares (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                file_id INTEGER NOT NULL,
                shared_with_user_id INTEGER NOT NULL,
                permission TEXT NOT NULL,
                shared_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (file_id) REFERENCES files (id),
                FOREIGN KEY (shared_with_user_id) REFERENCES users (id),
                UNIQUE(file_id, shared_with_user_id)
            )
        ''')
        
        self.conn.commit()
    
    def get_user(self, username):
        self.cursor.execute('SELECT * FROM users WHERE username = ?', (username,))
        return self.cursor.fetchone()
    
    def get_user_by_id(self, user_id):
        self.cursor.execute('SELECT * FROM users WHERE id = ?', (user_id,))
        return self.cursor.fetchone()
    
    def create_user(self, username, password, email):
        self.cursor.execute(
            'INSERT INTO users (username, password, email) VALUES (?, ?, ?)',
            (username, password, email)
        )
        self.conn.commit()
        return self.cursor.lastrowid
    
    def save_file(self, user_id, filename, original_size, compressed_size, 
                  compression_ratio, compression_savings, compression_method,
                  file_path, file_type, mime_type):
        self.cursor.execute('''
            INSERT INTO files (
                user_id, filename, original_size, compressed_size,
                compression_ratio, compression_savings, compression_method,
                file_path, file_type, mime_type, uploaded_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        ''', (user_id, filename, original_size, compressed_size,
              compression_ratio, compression_savings, compression_method,
              file_path, file_type, mime_type))
        self.conn.commit()
        return self.cursor.lastrowid
    
    def get_user_files(self, user_id):
        self.cursor.execute('''
            SELECT f.*, 
                   GROUP_CONCAT(fs.shared_with_user_id || ':' || fs.permission) as shares
            FROM files f
            LEFT JOIN file_shares fs ON f.id = fs.file_id
            WHERE f.user_id = ? OR fs.shared_with_user_id = ?
            GROUP BY f.id
            ORDER BY f.uploaded_at DESC
        ''', (user_id, user_id))
        return self.cursor.fetchall()
    
    def get_file(self, file_id):
        self.cursor.execute('SELECT * FROM files WHERE id = ?', (file_id,))
        return self.cursor.fetchone()
    
    def increment_downloads(self, file_id):
        self.cursor.execute(
            'UPDATE files SET downloads = downloads + 1 WHERE id = ?',
            (file_id,)
        )
        self.conn.commit()
    
    def share_file(self, file_id, user_id, permission):
        """Bagikan file ke user dengan permission (read/write)"""
        try:
            # Cek apakah sudah ada
            self.cursor.execute('''
                SELECT * FROM file_shares 
                WHERE file_id = ? AND shared_with_user_id = ?
            ''', (file_id, user_id))
            existing = self.cursor.fetchone()
            
            if existing:
                self.cursor.execute('''
                    UPDATE file_shares 
                    SET permission = ?, shared_at = CURRENT_TIMESTAMP
                    WHERE file_id = ? AND shared_with_user_id = ?
                ''', (permission, file_id, user_id))
            else:
                self.cursor.execute('''
                    INSERT INTO file_shares (file_id, shared_with_user_id, permission)
                    VALUES (?, ?, ?)
                ''', (file_id, user_id, permission))
            
            self.conn.commit()
            return True
        except Exception as e:
            print(f"Share error: {e}")
            return False
    
    def get_shared_with(self, file_id):
        """Ambil daftar user yang diberi akses ke file"""
        self.cursor.execute('''
            SELECT u.username, fs.permission, fs.shared_at
            FROM file_shares fs 
            JOIN users u ON fs.shared_with_user_id = u.id 
            WHERE fs.file_id = ?
            ORDER BY fs.shared_at DESC
        ''', (file_id,))
        return self.cursor.fetchall()
    
    def delete_file(self, file_id):
        """Hapus file dan semua data sharing terkait"""
        self.cursor.execute('DELETE FROM file_shares WHERE file_id = ?', (file_id,))
        self.cursor.execute('DELETE FROM files WHERE id = ?', (file_id,))
        self.conn.commit()
    
    def get_stats(self, user_id):
        """Ambil statistik untuk dashboard"""
        self.cursor.execute('''
            SELECT COUNT(*) FROM files 
            WHERE user_id = ? OR id IN (
                SELECT file_id FROM file_shares WHERE shared_with_user_id = ?
            )
        ''', (user_id, user_id))
        total_files = self.cursor.fetchone()[0]
        
        self.cursor.execute('''
            SELECT SUM(original_size) FROM files 
            WHERE user_id = ? OR id IN (
                SELECT file_id FROM file_shares WHERE shared_with_user_id = ?
            )
        ''', (user_id, user_id))
        total_size = self.cursor.fetchone()[0]
        if total_size is None:
            total_size = 0
        
        self.cursor.execute('''
            SELECT SUM(compressed_size) FROM files 
            WHERE user_id = ? OR id IN (
                SELECT file_id FROM file_shares WHERE shared_with_user_id = ?
            )
        ''', (user_id, user_id))
        total_compressed = self.cursor.fetchone()[0]
        if total_compressed is None:
            total_compressed = 0
        
        total_savings = total_size - total_compressed
        
        self.cursor.execute('''
            SELECT AVG(compression_ratio) FROM files 
            WHERE user_id = ? OR id IN (
                SELECT file_id FROM file_shares WHERE shared_with_user_id = ?
            )
        ''', (user_id, user_id))
        avg_ratio = self.cursor.fetchone()[0]
        if avg_ratio is None:
            avg_ratio = 0
        
        return {
            'total_files': total_files,
            'total_size': total_size,
            'total_compressed': total_compressed,
            'total_savings': total_savings,
            'avg_ratio': avg_ratio,
            'savings_percent': (total_savings / total_size * 100) if total_size > 0 else 0
        }
    
    def check_permission(self, file_id, user_id):
        """
        Cek permission user terhadap file
        Return: 'write', 'read', atau None
        """
        # Cek apakah user adalah pemilik
        self.cursor.execute('SELECT user_id FROM files WHERE id = ?', (file_id,))
        result = self.cursor.fetchone()
        if result and result[0] == user_id:
            return 'write'  # Pemilik memiliki akses write (bisa share)
        
        # Cek permission dari file_shares
        self.cursor.execute('''
            SELECT permission FROM file_shares 
            WHERE file_id = ? AND shared_with_user_id = ?
        ''', (file_id, user_id))
        result = self.cursor.fetchone()
        if result:
            return result[0]
        
        return None
    
    def remove_share(self, file_id, user_id):
        """Hapus share file untuk user tertentu"""
        self.cursor.execute('''
            DELETE FROM file_shares 
            WHERE file_id = ? AND shared_with_user_id = ?
        ''', (file_id, user_id))
        self.conn.commit()
        return self.cursor.rowcount > 0
    
    def close(self):
        self.conn.close()