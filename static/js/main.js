// Nav Toggle Premium
document.addEventListener('DOMContentLoaded', function() {
    const navToggle = document.querySelector('.nav-toggle-premium');
    const navMenu = document.querySelector('.nav-menu-premium');
    
    if (navToggle) {
        navToggle.addEventListener('click', function() {
            this.classList.toggle('active');
            navMenu.classList.toggle('active');
        });
    }
    
    // Flash messages auto-dismiss
    const flashMessages = document.querySelectorAll('.flash-message-premium');
    flashMessages.forEach(msg => {
        const closeBtn = msg.querySelector('.flash-close-premium');
        if (closeBtn) {
            closeBtn.addEventListener('click', function() {
                msg.style.opacity = '0';
                msg.style.transform = 'translateX(20px)';
                setTimeout(() => msg.remove(), 300);
            });
        }
        
        setTimeout(() => {
            if (msg) {
                msg.style.opacity = '0';
                msg.style.transform = 'translateX(20px)';
                setTimeout(() => msg.remove(), 300);
            }
        }, 5000);
    });
    
    // Password toggle
    const togglePassword = document.getElementById('togglePassword');
    const passwordInput = document.getElementById('password');
    
    if (togglePassword && passwordInput) {
        togglePassword.addEventListener('click', function() {
            const type = passwordInput.getAttribute('type') === 'password' ? 'text' : 'password';
            passwordInput.setAttribute('type', type);
            this.querySelector('i').classList.toggle('fa-eye');
            this.querySelector('i').classList.toggle('fa-eye-slash');
        });
    }
    
    // Password strength
    const strengthFill = document.getElementById('strengthFill');
    const strengthText = document.getElementById('strengthText');
    const reqLength = document.getElementById('reqLength');
    const reqNumber = document.getElementById('reqNumber');
    const reqUppercase = document.getElementById('reqUppercase');
    
    if (passwordInput) {
        passwordInput.addEventListener('input', function() {
            const password = this.value;
            let checks = 0;
            
            const hasLength = password.length >= 6;
            if (hasLength) checks++;
            updateRequirement(reqLength, hasLength);
            
            const hasNumber = /\d/.test(password);
            if (hasNumber) checks++;
            updateRequirement(reqNumber, hasNumber);
            
            const hasUppercase = /[A-Z]/.test(password);
            if (hasUppercase) checks++;
            updateRequirement(reqUppercase, hasUppercase);
            
            const strength = (checks / 3) * 100;
            strengthFill.style.width = strength + '%';
            
            let color, text;
            if (strength === 0) {
                color = '#E9ECEF';
                text = 'Kekuatan password: Kosong';
            } else if (strength <= 33) {
                color = '#FF6B6B';
                text = 'Kekuatan password: Lemah';
            } else if (strength <= 66) {
                color = '#FCC419';
                text = 'Kekuatan password: Sedang';
            } else {
                color = '#51CF66';
                text = 'Kekuatan password: Kuat';
            }
            
            strengthFill.style.background = color;
            strengthText.textContent = text;
            strengthText.style.color = color;
        });
    }
    
    function updateRequirement(element, met) {
        if (element) {
            if (met) {
                element.classList.add('met');
                const icon = element.querySelector('i');
                if (icon) icon.className = 'fas fa-check-circle';
            } else {
                element.classList.remove('met');
                const icon = element.querySelector('i');
                if (icon) icon.className = 'fas fa-circle';
            }
        }
    }
    
    // Animated counter for stats
    const counters = document.querySelectorAll('.stat-showcase-number');
    counters.forEach(counter => {
        const target = parseInt(counter.getAttribute('data-count'));
        const duration = 2000;
        const step = Math.max(1, Math.floor(target / 60));
        let current = 0;
        
        const updateCounter = () => {
            current += step;
            if (current >= target) {
                counter.textContent = target + '+';
                return;
            }
            counter.textContent = current;
            requestAnimationFrame(updateCounter);
        };
        
        const observer = new IntersectionObserver((entries) => {
            entries.forEach(entry => {
                if (entry.isIntersecting) {
                    updateCounter();
                    observer.unobserve(entry.target);
                }
            });
        });
        
        if (counter) observer.observe(counter);
    });
    
    // Search & Filter for files
    const searchInput = document.getElementById('searchFiles');
    const filterType = document.getElementById('filterType');
    const filterMethod = document.getElementById('filterMethod');
    const rows = document.querySelectorAll('.file-row');
    
    function filterFiles() {
        const searchTerm = searchInput ? searchInput.value.toLowerCase().trim() : '';
        const typeFilter = filterType ? filterType.value : 'all';
        const methodFilter = filterMethod ? filterMethod.value : 'all';
        
        rows.forEach(row => {
            const name = row.dataset.name || '';
            const type = row.dataset.type || '';
            const method = row.dataset.method || '';
            
            let show = true;
            if (searchTerm && !name.includes(searchTerm)) show = false;
            if (typeFilter !== 'all' && type !== typeFilter) show = false;
            if (methodFilter !== 'all' && method !== methodFilter) show = false;
            
            row.style.display = show ? '' : 'none';
        });
    }
    
    if (searchInput) searchInput.addEventListener('input', filterFiles);
    if (filterType) filterType.addEventListener('change', filterFiles);
    if (filterMethod) filterMethod.addEventListener('change', filterFiles);
});

// Format file size
function formatFileSize(bytes) {
    if (bytes === 0) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB', 'GB', 'TB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
}