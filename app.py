from flask import Flask, render_template, request, redirect, url_for, session, flash, send_file, jsonify
import os
import hashlib
import lzma
import zipfile
from PIL import Image
from datetime import datetime
import io
import shutil
import uuid
import sqlite3

from database import Database

app = Flask(__name__)
app.secret_key = 'smartdrive_secret_key_2026'
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 500 * 1024 * 1024  # 500MB

# ============ REGISTER CONTEXT PROCESSOR ============
@app.context_processor
def utility_processor():
    def format_size(size_bytes):
        """Format file size in human readable format"""
        if size_bytes is None:
            return 'N/A'
        if size_bytes == 0:
            return '0 B'
        
        units = ['B', 'KB', 'MB', 'GB', 'TB']
        i = 0
        size = float(size_bytes)
        while size >= 1024.0 and i < len(units) - 1:
            size /= 1024.0
            i += 1
        
        return f"{size:.2f} {units[i]}"
    
    return dict(format_size=format_size)

# ============ REGISTER TEMPLATE FILTER ============
@app.template_filter('format_size')
def format_size_filter(size_bytes):
    """Format file size in human readable format"""
    if size_bytes is None:
        return 'N/A'
    if size_bytes == 0:
        return '0 B'
    
    units = ['B', 'KB', 'MB', 'GB', 'TB']
    i = 0
    size = float(size_bytes)
    while size >= 1024.0 and i < len(units) - 1:
        size /= 1024.0
        i += 1
    
    return f"{size:.2f} {units[i]}"

# Initialize database
db = Database()

# Ensure upload directories exist
os.makedirs(os.path.join(app.config['UPLOAD_FOLDER'], 'original'), exist_ok=True)
os.makedirs(os.path.join(app.config['UPLOAD_FOLDER'], 'compressed'), exist_ok=True)
os.makedirs(os.path.join(app.config['UPLOAD_FOLDER'], 'temp'), exist_ok=True)

# ============ ROUTES ============
@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        email = request.form['email']
        
        hashed_password = hashlib.sha256(password.encode()).hexdigest()
        
        try:
            user_id = db.create_user(username, hashed_password, email)
            session['user_id'] = user_id
            session['username'] = username
            flash('Registration successful! Welcome to SMARTDRIVE.', 'success')
            return redirect(url_for('dashboard'))
        except sqlite3.IntegrityError:
            flash('Username or email already exists.', 'danger')
    
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        user = db.get_user(username)
        if user:
            hashed_password = hashlib.sha256(password.encode()).hexdigest()
            if user[2] == hashed_password:
                session['user_id'] = user[0]
                session['username'] = user[1]
                flash('Login successful!', 'success')
                return redirect(url_for('dashboard'))
        
        flash('Invalid username or password.', 'danger')
    
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('index'))

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    stats = db.get_stats(session['user_id'])
    recent_files = db.get_user_files(session['user_id'])[:5]
    
    return render_template('dashboard.html', stats=stats, recent_files=recent_files)

# ============ COMPRESSION METHODS ============
def compress_lzma(data, filename):
    compressed = lzma.compress(data)
    return compressed, 'lzma'

def compress_jpeg(data, filename):
    try:
        img = Image.open(io.BytesIO(data))
        if img.mode in ('RGBA', 'LA'):
            background = Image.new('RGB', img.size, (255, 255, 255))
            background.paste(img, mask=img.split()[-1])
            img = background
        
        output = io.BytesIO()
        img.save(output, format='JPEG', quality=85, optimize=True)
        return output.getvalue(), 'jpeg'
    except Exception as e:
        print(f"JPEG compression error: {e}")
        return data, 'original'

def compress_png(data, filename):
    try:
        img = Image.open(io.BytesIO(data))
        output = io.BytesIO()
        img.save(output, format='PNG', optimize=True)
        return output.getvalue(), 'png'
    except Exception as e:
        print(f"PNG compression error: {e}")
        return data, 'original'

def compress_zip(data, filename):
    try:
        zip_buffer = io.BytesIO()
        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
            zip_file.writestr(filename, data)
        return zip_buffer.getvalue(), 'zip'
    except Exception as e:
        print(f"ZIP compression error: {e}")
        return data, 'original'

def choose_compression_method(data, filename, method='auto'):
    file_ext = os.path.splitext(filename)[1].lower()
    
    if method == 'lzma':
        return compress_lzma(data, filename)
    elif method == 'jpeg':
        return compress_jpeg(data, filename)
    elif method == 'png':
        return compress_png(data, filename)
    elif method == 'zip':
        return compress_zip(data, filename)
    
    if file_ext in ['.txt', '.log', '.csv', '.json', '.xml', '.html', '.css', '.js']:
        return compress_lzma(data, filename)
    elif file_ext in ['.jpg', '.jpeg']:
        return compress_jpeg(data, filename)
    elif file_ext in ['.png']:
        return compress_png(data, filename)
    else:
        return compress_zip(data, filename)

def decompress_file(file_path, original_filename):
    file_ext = os.path.splitext(original_filename)[1].lower()
    
    with open(file_path, 'rb') as f:
        data = f.read()
    
    try:
        if file_ext == '.txt':
            try:
                return lzma.decompress(data)
            except:
                return data
        elif file_ext in ['.jpg', '.jpeg', '.png']:
            return data
        elif file_ext == '.zip':
            try:
                zip_buffer = io.BytesIO(data)
                with zipfile.ZipFile(zip_buffer, 'r') as zip_file:
                    first_file = zip_file.namelist()[0]
                    return zip_file.read(first_file)
            except:
                return data
        else:
            return data
    except:
        return data

# ============ UPLOAD ROUTE ============
@app.route('/upload', methods=['GET', 'POST'])
def upload():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        if 'file' not in request.files:
            flash('No file selected.', 'danger')
            return redirect(request.url)
        
        file = request.files['file']
        if file.filename == '':
            flash('No file selected.', 'danger')
            return redirect(request.url)
        
        compression_method = request.form.get('compression_method', 'auto')
        
        try:
            file_data = file.read()
            original_size = len(file_data)
            filename = file.filename
            
            file_ext = os.path.splitext(filename)[1].lower()
            mime_type = file.content_type or 'application/octet-stream'
            
            compressed_data, method_used = choose_compression_method(file_data, filename, compression_method)
            compressed_size = len(compressed_data)
            
            compression_ratio = (1 - compressed_size / original_size) * 100 if original_size > 0 else 0
            compression_savings = original_size - compressed_size
            
            unique_id = str(uuid.uuid4())[:8]
            compressed_filename = f"{unique_id}_{filename}"
            
            compressed_path = os.path.join(
                app.config['UPLOAD_FOLDER'], 
                'compressed', 
                compressed_filename
            )
            
            with open(compressed_path, 'wb') as f:
                f.write(compressed_data)
            
            original_path = os.path.join(
                app.config['UPLOAD_FOLDER'],
                'original',
                f"{unique_id}_{filename}"
            )
            with open(original_path, 'wb') as f:
                f.write(file_data)
            
            if file_ext in ['.jpg', '.jpeg', '.png', '.gif', '.bmp']:
                file_type = 'image'
            elif file_ext in ['.mp4', '.avi', '.mkv', '.mov']:
                file_type = 'video'
            elif file_ext in ['.mp3', '.wav', '.ogg']:
                file_type = 'audio'
            elif file_ext in ['.txt', '.log', '.csv', '.json', '.xml']:
                file_type = 'text'
            else:
                file_type = 'other'
            
            db.save_file(
                user_id=session['user_id'],
                filename=filename,
                original_size=original_size,
                compressed_size=compressed_size,
                compression_ratio=compression_ratio,
                compression_savings=compression_savings,
                compression_method=method_used,
                file_path=compressed_path,
                file_type=file_type,
                mime_type=mime_type
            )
            
            flash(f'File uploaded and compressed successfully! (Method: {method_used})', 'success')
            return redirect(url_for('files'))
            
        except Exception as e:
            flash(f'Error uploading file: {str(e)}', 'danger')
            return redirect(request.url)
    
    return render_template('upload.html', compression_methods=['auto', 'lzma', 'jpeg', 'png', 'zip'])

# ============ FILES ROUTE ============
@app.route('/files')
def files():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    user_id = session['user_id']
    user_files = db.get_user_files(user_id)
    return render_template('files.html', files=user_files)

# ============ DOWNLOAD ROUTE ============
@app.route('/download/<int:file_id>')
def download(file_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    user_id = session['user_id']
    file_data = db.get_file(file_id)
    
    if not file_data:
        flash('File not found.', 'danger')
        return redirect(url_for('files'))
    
    # Cek permission menggunakan check_permission
    permission = db.check_permission(file_id, user_id)
    
    # Jika tidak ada permission sama sekali
    if permission is None:
        flash('You do not have permission to download this file.', 'danger')
        return redirect(url_for('files'))
    
    # Read dan Write semuanya bisa download
    if permission not in ['read', 'write']:
        flash('You do not have permission to download this file.', 'danger')
        return redirect(url_for('files'))
    
    try:
        with open(file_data[8], 'rb') as f:
            compressed_data = f.read()
        
        original_data = decompress_file(file_data[8], file_data[2])
        db.increment_downloads(file_id)
        
        return send_file(
            io.BytesIO(original_data),
            download_name=file_data[2],
            as_attachment=True
        )
        
    except Exception as e:
        flash(f'Error downloading file: {str(e)}', 'danger')
        return redirect(url_for('files'))

# ============ SHARE ROUTE - HANYA WRITE ============
@app.route('/share/<int:file_id>', methods=['GET', 'POST'])
def share_file(file_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    user_id = session['user_id']
    file_data = db.get_file(file_id)
    
    if not file_data:
        flash('File not found.', 'danger')
        return redirect(url_for('files'))
    
    # Cek permission
    permission = db.check_permission(file_id, user_id)
    
    # Hanya WRITE yang bisa share
    if permission != 'write':
        flash('Only users with Write access can share this file.', 'danger')
        return redirect(url_for('files'))
    
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        share_permission = request.form.get('permission', 'read')
        
        if not username:
            flash('Please enter a username.', 'danger')
            return redirect(request.url)
        
        user = db.get_user(username)
        if not user:
            flash(f'User "{username}" not found.', 'danger')
            return redirect(request.url)
        
        if user[0] == user_id:
            flash('You cannot share a file with yourself.', 'danger')
            return redirect(request.url)
        
        try:
            success = db.share_file(file_id, user[0], share_permission)
            if success:
                flash(f'File shared with {username} ({share_permission} access).', 'success')
            else:
                flash('Error sharing file.', 'danger')
            return redirect(url_for('files'))
        except Exception as e:
            flash(f'Error sharing file: {str(e)}', 'danger')
            return redirect(request.url)
    
    shares = db.get_shared_with(file_id)
    return render_template('share.html', file=file_data, shares=shares)

# ============ DELETE ROUTE - HANYA PEMILIK ============
@app.route('/delete/<int:file_id>')
def delete_file(file_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    user_id = session['user_id']
    file_data = db.get_file(file_id)
    
    if not file_data:
        flash('File not found.', 'danger')
        return redirect(url_for('files'))
    
    # Hanya pemilik yang bisa hapus
    if file_data[1] != user_id:
        flash('Only the owner can delete this file.', 'danger')
        return redirect(url_for('files'))
    
    try:
        compressed_path = file_data[8]
        if os.path.exists(compressed_path):
            os.remove(compressed_path)
        
        original_filename = os.path.basename(compressed_path)
        original_path = os.path.join(
            app.config['UPLOAD_FOLDER'],
            'original',
            original_filename
        )
        if os.path.exists(original_path):
            os.remove(original_path)
        
        db.delete_file(file_id)
        flash('File deleted successfully.', 'success')
    except Exception as e:
        flash(f'Error deleting file: {str(e)}', 'danger')
    
    return redirect(url_for('files'))

# ============ API ROUTES ============
@app.route('/api/analyze/<int:file_id>')
def analyze_file(file_id):
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    user_id = session['user_id']
    file_data = db.get_file(file_id)
    
    if not file_data:
        return jsonify({'error': 'File not found'}), 404
    
    permission = db.check_permission(file_id, user_id)
    if permission is None:
        return jsonify({'error': 'Permission denied'}), 403
    
    analysis = {
        'filename': file_data[2],
        'original_size': file_data[3],
        'original_size_formatted': format_size_filter(file_data[3]),
        'compressed_size': file_data[4],
        'compressed_size_formatted': format_size_filter(file_data[4]) if file_data[4] else 'N/A',
        'compression_ratio': round(file_data[5], 2) if file_data[5] else 0,
        'compression_savings': file_data[6] if file_data[6] else 0,
        'compression_savings_formatted': format_size_filter(file_data[6]) if file_data[6] else 'N/A',
        'method': file_data[7],
        'file_type': file_data[9],
        'mime_type': file_data[10],
        'downloads': file_data[11],
        'uploaded_at': file_data[12]
    }
    
    return jsonify(analysis)

@app.route('/api/stats')
def api_stats():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    stats = db.get_stats(session['user_id'])
    stats['total_size_formatted'] = format_size_filter(stats['total_size'])
    stats['total_compressed_formatted'] = format_size_filter(stats['total_compressed'])
    stats['total_savings_formatted'] = format_size_filter(stats['total_savings'])
    
    return jsonify(stats)

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)