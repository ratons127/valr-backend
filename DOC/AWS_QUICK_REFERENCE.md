# AWS Deployment - Quick Reference

## Quick Setup Summary

### 1️⃣ AWS Resources (5-10 minutes to create)
```bash
# What you need in AWS:
- EC2 (3x t3.medium) - for Uvicorn servers
- RDS MySQL (db.t3.small) - database
- ElastiCache Redis - for WebSockets & cache
- S3 (2 buckets) - media & static files
- ALB - load balancer
- ACM/Let's Encrypt - SSL certificates
- Route 53 - DNS
```

### 2️⃣ EC2 Setup (20-30 minutes)
```bash
# SSH into EC2
ssh -i key.pem ubuntu@your-ec2-ip

# Install dependencies
sudo apt update && sudo apt install -y python3.12 python3.12-venv \
    git nginx mysql-client-8.0 supervisor certbot python3-certbot-nginx

# Clone & setup
git clone your-repo /var/www/rongever
cd /var/www/rongever
python3.12 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Configure environment
nano .env  # Add all required variables

# Run migrations
python manage.py migrate --noinput
python manage.py collectstatic --noinput

# Test
python -m uvicorn rongever.asgi:application --host 0.0.0.0 --port 8000
```

### 3️⃣ Configure Supervisor (5 minutes)
```bash
# Copy config to /etc/supervisor/conf.d/rongever.conf
# (See AWS_DEPLOYMENT_GUIDE.md for full config)

# Start services
sudo supervisorctl reread
sudo supervisorctl update
sudo supervisorctl start rongever:*
```

### 4️⃣ Configure Nginx (5 minutes)
```bash
# Copy Nginx config to /etc/nginx/sites-available/rongever
# (See AWS_DEPLOYMENT_GUIDE.md for full config)

sudo ln -sf /etc/nginx/sites-available/rongever /etc/nginx/sites-enabled/rongever
sudo nginx -t
sudo systemctl restart nginx
```

### 5️⃣ SSL Certificate (5 minutes)
```bash
# Option A: Let's Encrypt
sudo certbot certonly --nginx -d api.yourdomain.com

# Option B: AWS ACM (attach via Console)
# Request certificate → Validate DNS → Attach to ALB
```

### 6️⃣ Load Balancer Setup (10 minutes, in AWS Console)
```
1. Create target group (port 8000)
2. Add 3 EC2 instances
3. Create ALB listeners:
   - 80 → Redirect to HTTPS
   - 443 → Target group (with SSL)
4. Point Route 53 to ALB
```

---

## Common Commands

```bash
# View status
sudo supervisorctl status rongever:*

# View logs
sudo tail -f /var/log/rongever/uvicorn-8000.out.log

# Restart services
sudo supervisorctl restart rongever:*

# Test database
mysql -h your-rds.amazonaws.com -u dbadmin -p -e "SELECT 1;"

# Test Redis
redis-cli -h your-redis.cache.amazonaws.com ping

# Deploy updates
cd /var/www/rongever && git pull && \
source venv/bin/activate && \
pip install -r requirements.txt && \
python manage.py migrate && \
python manage.py collectstatic --noinput && \
sudo supervisorctl restart rongever:*
```

---

## Environment Variables Template

```env
# Django
SECRET_KEY=generate-50-char-random-string-here
DEBUG=False
ALLOWED_HOSTS=api.yourdomain.com,yourdomain.com

# Database
DB_ENGINE=django.db.backends.mysql
DB_NAME=rongever_prod
DB_USER=dbadmin
DB_PASSWORD=your-strong-password
DB_HOST=your-rds-endpoint.amazonaws.com
DB_PORT=3306

# Redis
REDIS_HOST=your-redis-endpoint.cache.amazonaws.com
REDIS_PORT=6379

# S3
AWS_ACCESS_KEY_ID=your-iam-key
AWS_SECRET_ACCESS_KEY=your-iam-secret
AWS_STORAGE_BUCKET_NAME=rongever-prod-media
AWS_S3_REGION_NAME=us-east-1

# Email
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_HOST_USER=your-email@gmail.com
EMAIL_HOST_PASSWORD=app-password

# Firebase (if using)
FIREBASE_CREDENTIALS_PATH=/var/www/rongever/firebase-credentials.json
```

---

## Monitoring Commands

```bash
# Real-time system monitor
htop

# Database connections
mysql -h your-rds.amazonaws.com -u dbadmin -p -e "SHOW PROCESSLIST;"

# Redis memory
redis-cli -h your-redis.cache.amazonaws.com INFO memory

# Disk usage
du -sh /var/www/rongever
du -sh /var/log/rongever

# Network connections
netstat -tuln | grep LISTEN

# Application errors
grep ERROR /var/log/rongever/uvicorn-*.out.log

# Nginx errors
sudo tail -f /var/log/nginx/error.log
```

---

## Troubleshooting Quick Links

| Issue | Command | Fix |
|-------|---------|-----|
| WebSocket not working | `sudo tail -f /var/log/nginx/error.log` | Check Nginx upgrade header |
| Notifications failing | `redis-cli ping` | Verify Redis connection |
| Database errors | `mysql ... -e "SELECT 1;"` | Check RDS security group |
| S3 upload fails | `aws s3 ls s3://bucket` | Verify IAM permissions |
| High CPU | `htop` | Check Uvicorn worker count |
| SSL certificate error | `sudo certbot certificates` | Renew certificate |

---

## Important: Update settings.py for Production

```python
# Add to rongever/settings.py

# Channel Layers (Redis)
CHANNEL_LAYERS = {
    'default': {
        'BACKEND': 'channels_redis.core.RedisChannelLayer',
        'CONFIG': {
            "hosts": [(os.getenv('REDIS_HOST'), int(os.getenv('REDIS_PORT', 6379)))],
        },
    },
}

# S3 Media Storage
if not DEBUG:
    DEFAULT_FILE_STORAGE = 'storages.backends.s3boto3.S3Boto3Storage'
    STATIC_URL = 'https://cdn.yourdomain.com/static/'

# Security
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
```

---

## Scaling Up (Later)

When you need to scale:

```bash
# Add more EC2 instances and register with ALB
# Increase RDS instance class
# Enable RDS read replicas for read-heavy loads
# Add CloudFront for static content
# Enable auto-scaling groups in ALB

# Monitor costs
aws ce get-cost-and-usage --time-period ... --metrics UnblendedCost
```

---

**For full details, see: AWS_DEPLOYMENT_GUIDE.md**
