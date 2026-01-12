# AWS Deployment Guide - Rongever AI Server

**Last Updated:** January 2026  
**Django Version:** 5.2.8  
**Python Version:** 3.12+  
**Channels/WebSocket:** Yes (with Redis)

---

## Table of Contents
1. [Architecture Overview](#architecture-overview)
2. [AWS Resources Setup](#aws-resources-setup)
3. [Pre-Deployment Checklist](#pre-deployment-checklist)
4. [Step-by-Step Deployment](#step-by-step-deployment)
5. [Post-Deployment Configuration](#post-deployment-configuration)
6. [Monitoring & Maintenance](#monitoring--maintenance)
7. [Troubleshooting](#troubleshooting)

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────┐
│                    AWS Infrastructure                        │
└─────────────────────────────────────────────────────────────┘
                              │
                    ┌─────────┴──────────┐
                    ▼                    ▼
          ┌────────────────┐    ┌──────────────────┐
          │ Route 53 (DNS) │    │ CloudFront (CDN) │
          └────────────────┘    └──────────────────┘
                    │                    │
                    └─────────┬──────────┘
                              ▼
                    ┌──────────────────┐
                    │ Application Load │
                    │ Balancer (ALB)   │
                    └────────┬─────────┘
                             │
            ┌────────────────┼────────────────┐
            ▼                ▼                ▼
      ┌──────────┐      ┌──────────┐    ┌──────────┐
      │EC2 (Web) │      │EC2 (Web) │    │EC2 (Web) │
      │Uvicorn   │      │Uvicorn   │    │Uvicorn   │
      │8000/8001 │      │8000/8001 │    │8000/8001 │
      └──────────┘      └──────────┘    └──────────┘
            │                ▼                │
            └─────────┬──────┴────────┬───────┘
                      ▼              ▼
              ┌──────────────┐  ┌──────────────┐
              │ RDS MySQL    │  │ ElastiCache  │
              │ Multi-AZ     │  │ Redis        │
              └──────────────┘  └──────────────┘
                      │
                      ▼
              ┌──────────────┐
              │ S3 (Media &  │
              │ Static Files)│
              └──────────────┘
```

---

## AWS Resources Setup

### Required AWS Services:
- **EC2**: Application servers (3 instances minimum for Uvicorn)
- **RDS**: MySQL database (Multi-AZ for high availability)
- **ElastiCache**: Redis for WebSocket/Channel layers
- **S3**: Static files and media storage
- **ALB**: Application Load Balancer
- **Route 53**: DNS management
- **CloudFront**: CDN for static content
- **CloudWatch**: Monitoring and logs
- **ACM**: SSL/TLS certificates

### 1. Create EC2 Instances

#### Instance Specifications:
```
- AMI: Ubuntu 22.04 LTS (ami-xxxxxxxxxxxx)
- Instance Type: t3.medium or t3.large (minimum for production)
- Count: 3 instances for load balancing
- Storage: 30GB gp3 EBS volume
- Security Group: Create new with rules below
- IAM Role: Create with S3, CloudWatch, RDS access
```

#### Security Group Rules:
```
Inbound Rules:
- HTTP (80): 0.0.0.0/0 (from ALB only)
- HTTPS (443): 0.0.0.0/0 (from ALB only)
- SSH (22): Your IP/Security Team IPs only
- TCP 8000-8002: From ALB security group
- TCP 6379 (Redis): From ElastiCache security group

Outbound Rules:
- All traffic allowed to RDS security group
- All traffic allowed to ElastiCache security group
- HTTPS to internet (pip install, external APIs)
```

### 2. Create RDS MySQL Database

```yaml
Database Setup:
  Engine: MySQL 8.0
  Instance Class: db.t3.small (minimum)
  Multi-AZ: Yes (for production)
  Storage: 100GB gp3
  Backup Retention: 30 days
  Preferred Backup Window: 02:00-03:00 UTC
  
Database Configuration:
  - DB Name: rongever_prod
  - Master Username: dbadmin
  - Master Password: [Generate strong 32-char password]
  - Port: 3306
  - VPC: Same as EC2 instances
  - DB Subnet Group: Create multi-AZ subnet group
  - Public Accessibility: No (only from EC2)
  - Security Group: Allow port 3306 from EC2 security group
```

### 3. Create ElastiCache Redis Cluster

```yaml
Redis Setup:
  Engine: Redis 7.x
  Node Type: cache.t3.micro (development) or cache.t3.small (production)
  Number of Nodes: 1 (or 3 for cluster mode)
  Automatic Failover: Yes
  Subnet Group: Create multi-AZ subnet group
  Security Group: Allow port 6379 from EC2 security group
  
Parameters:
  maxmemory-policy: allkeys-lru
  timeout: 300
```

### 4. Create S3 Buckets

```bash
# Main bucket for media and static files
aws s3 mb s3://rongever-prod-media
aws s3 mb s3://rongever-prod-static

# Enable versioning for production
aws s3api put-bucket-versioning \
  --bucket rongever-prod-media \
  --versioning-configuration Status=Enabled

# Block public access
aws s3api put-public-access-block \
  --bucket rongever-prod-media \
  --public-access-block-configuration \
  "BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true"
```

### 5. Create Application Load Balancer

```yaml
ALB Configuration:
  Name: rongever-prod-alb
  Scheme: internet-facing
  IP Address Type: ipv4
  VPC: Select your VPC
  Subnets: Select at least 2 AZs
  
  Listeners:
    - Port 80 (HTTP): Redirect to HTTPS
    - Port 443 (HTTPS): Forward to target group
  
  Target Group:
    - Name: rongever-prod-tg
    - Protocol: HTTP
    - Port: 8000
    - VPC: Your VPC
    - Health Check:
      Path: /health/
      Port: 8000
      Interval: 30 seconds
      Timeout: 5 seconds
      Healthy Threshold: 2
      Unhealthy Threshold: 3
```

### 6. DNS and SSL Setup (Route 53 + ACM)

```bash
# Create hosted zone in Route 53
aws route53 create-hosted-zone \
  --name api.yourdomain.com \
  --caller-reference $(date +%s)

# Create SSL certificate in ACM
aws acm request-certificate \
  --domain-name api.yourdomain.com \
  --subject-alternative-names api.yourdomain.com www.api.yourdomain.com \
  --validation-method DNS

# Add DNS records to Route 53 pointing to ALB
```

---

## Pre-Deployment Checklist

- [ ] AWS account created and configured
- [ ] All required AWS resources created
- [ ] IAM roles and policies configured
- [ ] VPC and security groups set up
- [ ] SSL certificates created in ACM
- [ ] Domain registered and DNS configured
- [ ] RDS database initialized
- [ ] Redis cluster running
- [ ] S3 buckets created
- [ ] Environment variables prepared
- [ ] Database migrations tested locally
- [ ] Static files collected
- [ ] Media files backup created

---

## Step-by-Step Deployment

### Phase 1: EC2 Instance Setup

#### 1.1 Connect to EC2 Instance

```bash
# Connect via SSH
ssh -i your-key.pem ubuntu@ec2-xxxxx.compute.amazonaws.com

# Update system packages
sudo apt update
sudo apt upgrade -y

# Install required system dependencies
sudo apt install -y \
    python3.12 \
    python3-pip \
    python3.12-venv \
    python3-dev \
    build-essential \
    libssl-dev \
    libffi-dev \
    git \
    nginx \
    postgresql-client \
    mysql-client-8.0 \
    redis-tools \
    curl \
    wget \
    supervisor \
    certbot \
    python3-certbot-nginx
```

#### 1.2 Configure IAM Role for EC2

```bash
# Create IAM role policy
cat > /tmp/ec2-policy.json <<EOF
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "s3:GetObject",
        "s3:PutObject",
        "s3:DeleteObject",
        "s3:ListBucket"
      ],
      "Resource": [
        "arn:aws:s3:::rongever-prod-media",
        "arn:aws:s3:::rongever-prod-media/*",
        "arn:aws:s3:::rongever-prod-static",
        "arn:aws:s3:::rongever-prod-static/*"
      ]
    },
    {
      "Effect": "Allow",
      "Action": [
        "cloudwatch:PutMetricData",
        "logs:CreateLogGroup",
        "logs:CreateLogStream",
        "logs:PutLogEvents"
      ],
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "rds:DescribeDBInstances"
      ],
      "Resource": "*"
    }
  ]
}
EOF
```

#### 1.3 Clone Repository

```bash
# Create app directory
sudo mkdir -p /var/www/rongever
sudo chown ubuntu:ubuntu /var/www/rongever

# Clone repository
cd /var/www/rongever
git clone https://github.com/DSwithSiam/rongever.git .
cd /root/backend/rongever

# Create virtual environment
python3.12 -m venv venv
source venv/bin/activate

# Install dependencies
pip install --upgrade pip
pip install -r requirements.txt
```

#### 1.4 Configure Environment Variables

```bash
# Create .env file
sudo nano /var/www/rongever/.env
```

Add the following:

```env
# Django
SECRET_KEY=your-django-secret-key-here-min-50-chars
DEBUG=False
ALLOWED_HOSTS=api.yourdomain.com,your-domain.com

# Database
DB_ENGINE=django.db.backends.mysql
DB_NAME=rongever_prod
DB_USER=dbadmin
DB_PASSWORD=your-rds-password
DB_HOST=your-rds-endpoint.us-east-1.rds.amazonaws.com
DB_PORT=3306

# Redis
REDIS_HOST=your-elasticache-endpoint.ng.0001.use1.cache.amazonaws.com
REDIS_PORT=6379
REDIS_PASSWORD=your-redis-password (if required)

# S3
AWS_ACCESS_KEY_ID=your-iam-access-key
AWS_SECRET_ACCESS_KEY=your-iam-secret-key
AWS_STORAGE_BUCKET_NAME=rongever-prod-media
AWS_S3_REGION_NAME=us-east-1
AWS_S3_CUSTOM_DOMAIN=cdn.yourdomain.com

# Email
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_HOST_USER=your-email@gmail.com
EMAIL_HOST_PASSWORD=your-app-password
EMAIL_USE_TLS=True

# Firebase (if using)
FIREBASE_CREDENTIALS_PATH=/var/www/rongever/firebase-credentials.json

# Logging
LOG_LEVEL=INFO
```

#### 1.5 Initialize Database

```bash
# Activate virtual environment
cd /var/www/rongever
source venv/bin/activate

# Run migrations
python manage.py migrate --noinput

# Create superuser (optional for first time only)
python manage.py createsuperuser

# Collect static files
python manage.py collectstatic --noinput

# Check for any errors
python manage.py check
```

#### 1.6 Test Uvicorn Locally

```bash
# Test Uvicorn server
python -m uvicorn rongever.asgi:application \
    --host 0.0.0.0 \
    --port 8000 \
    --workers 4
```

### Phase 2: Configure Supervisor for Process Management

#### 2.1 Create Supervisor Configuration

```bash
# Create supervisor config for 3 Uvicorn instances
sudo nano /etc/supervisor/conf.d/rongever.conf
```

Add the following:

```ini
[program:rongever-uvicorn-8000]
command=/var/www/rongever/venv/bin/python -m uvicorn \
    rongever.asgi:application \
    --host 0.0.0.0 \
    --port 8000 \
    --workers 4
directory=/var/www/rongever
user=ubuntu
autostart=true
autorestart=true
stderr_logfile=/var/log/rongever/uvicorn-8000.err.log
stdout_logfile=/var/log/rongever/uvicorn-8000.out.log
environment=PATH="/var/www/rongever/venv/bin",PYTHONUNBUFFERED=1

[program:rongever-uvicorn-8001]
command=/var/www/rongever/venv/bin/python -m uvicorn \
    rongever.asgi:application \
    --host 0.0.0.0 \
    --port 8001 \
    --workers 4
directory=/var/www/rongever
user=ubuntu
autostart=true
autorestart=true
stderr_logfile=/var/log/rongever/uvicorn-8001.err.log
stdout_logfile=/var/log/rongever/uvicorn-8001.out.log
environment=PATH="/var/www/rongever/venv/bin",PYTHONUNBUFFERED=1

[program:rongever-uvicorn-8002]
command=/var/www/rongever/venv/bin/python -m uvicorn \
    rongever.asgi:application \
    --host 0.0.0.0 \
    --port 8002 \
    --workers 4
directory=/var/www/rongever
user=ubuntu
autostart=true
autorestart=true
stderr_logfile=/var/log/rongever/uvicorn-8002.err.log
stdout_logfile=/var/log/rongever/uvicorn-8002.out.log
environment=PATH="/var/www/rongever/venv/bin",PYTHONUNBUFFERED=1

[group:rongever]
programs=rongever-uvicorn-8000,rongever-uvicorn-8001,rongever-uvicorn-8002
```

#### 2.2 Configure Nginx Reverse Proxy

```bash
# Backup default Nginx config
sudo cp /etc/nginx/sites-available/default /etc/nginx/sites-available/default.bak

# Create Rongever Nginx config
sudo nano /etc/nginx/sites-available/rongever
```

Add the following:

```nginx
upstream rongever_app {
    least_conn;
    server 127.0.0.1:8000;
    server 127.0.0.1:8001;
    server 127.0.0.1:8002;
}

# Redirect HTTP to HTTPS
server {
    listen 80;
    server_name api.yourdomain.com;
    
    location /.well-known/acme-challenge/ {
        root /var/www/certbot;
    }
    
    location / {
        return 301 https://$server_name$request_uri;
    }
}

# HTTPS Server
server {
    listen 443 ssl http2;
    server_name api.yourdomain.com;

    # SSL certificates from Let's Encrypt
    ssl_certificate /etc/letsencrypt/live/api.yourdomain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/api.yourdomain.com/privkey.pem;
    
    # SSL security headers
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers HIGH:!aNULL:!MD5;
    ssl_prefer_server_ciphers on;
    
    # Security headers
    add_header X-Frame-Options "SAMEORIGIN" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header X-XSS-Protection "1; mode=block" always;
    add_header Referrer-Policy "strict-origin-when-cross-origin" always;

    # Gzip compression
    gzip on;
    gzip_types text/plain text/css application/json application/javascript text/xml application/xml;
    gzip_min_length 1000;

    # Timeouts
    proxy_connect_timeout 60s;
    proxy_send_timeout 60s;
    proxy_read_timeout 60s;

    # Main API endpoint
    location / {
        proxy_pass http://rongever_app;
        proxy_http_version 1.1;
        
        # Headers
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # WebSocket support
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }

    # Static files (optional - use CloudFront in production)
    location /static/ {
        alias /var/www/rongever/staticfiles/;
        expires 30d;
        add_header Cache-Control "public, immutable";
    }

    # Health check endpoint
    location /health/ {
        proxy_pass http://rongever_app;
        access_log off;
    }
}
```

#### 2.3 Enable Nginx Site and Start Services

```bash
# Enable Nginx site
sudo ln -sf /etc/nginx/sites-available/rongever /etc/nginx/sites-enabled/rongever
sudo rm -f /etc/nginx/sites-enabled/default

# Test Nginx configuration
sudo nginx -t

# Restart Nginx
sudo systemctl restart nginx

# Create log directories
sudo mkdir -p /var/log/rongever
sudo chown ubuntu:ubuntu /var/log/rongever

# Update Supervisor
sudo supervisorctl reread
sudo supervisorctl update

# Start all Uvicorn instances
sudo supervisorctl start rongever:*

# Check status
sudo supervisorctl status
```

### Phase 3: SSL Certificate Setup

#### 3.1 Using AWS Certificate Manager (ACM)

```bash
# Request certificate via AWS CLI
aws acm request-certificate \
  --domain-name api.yourdomain.com \
  --subject-alternative-names api.yourdomain.com www.api.yourdomain.com \
  --region us-east-1

# Attach to ALB listeners in AWS Console
```

OR

#### 3.2 Using Let's Encrypt (Certbot)

```bash
# Install Certbot for Nginx
sudo certbot certonly --nginx -d api.yourdomain.com

# Auto-renewal (every day at 2 AM)
sudo systemctl enable certbot.timer
sudo systemctl start certbot.timer

# Test renewal
sudo certbot renew --dry-run
```

### Phase 4: Configure Application Load Balancer

```bash
# In AWS Console:
# 1. Create target group (rongever-prod-tg)
# 2. Add 3 EC2 instances to target group
# 3. Create ALB listeners:
#    - Port 80 → Redirect to HTTPS
#    - Port 443 → rongever-prod-tg (with SSL cert)
# 4. Add Route 53 records pointing to ALB DNS
```

### Phase 5: Database Backup and Monitoring

```bash
# Test database connection
mysql -h your-rds-endpoint.rds.amazonaws.com \
  -u dbadmin \
  -p rongever_prod

# Verify Redis connection
redis-cli -h your-elasticache-endpoint.ng.0001.use1.cache.amazonaws.com ping

# Check application logs
sudo tail -f /var/log/rongever/uvicorn-8000.out.log
```

---

## Post-Deployment Configuration

### 1. Configure CloudWatch Monitoring

```bash
# Create custom metrics for monitoring
aws cloudwatch put-metric-alarm \
  --alarm-name rongever-high-cpu \
  --alarm-description "Alert when CPU exceeds 80%" \
  --metric-name CPUUtilization \
  --namespace AWS/EC2 \
  --statistic Average \
  --period 300 \
  --threshold 80 \
  --comparison-operator GreaterThanThreshold
```

### 2. Set Up Application Logging

Create Django logging configuration in `settings.py`:

```python
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '{levelname} {asctime} {module} {message}',
            'style': '{',
        },
    },
    'handlers': {
        'file': {
            'level': 'INFO',
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': '/var/log/rongever/django.log',
            'maxBytes': 1024 * 1024 * 10,  # 10MB
            'backupCount': 10,
            'formatter': 'verbose',
        },
        'console': {
            'level': 'DEBUG',
            'class': 'logging.StreamHandler',
            'formatter': 'verbose',
        },
    },
    'loggers': {
        'django': {
            'handlers': ['file', 'console'],
            'level': 'INFO',
            'propagate': True,
        },
        'support_chat': {
            'handlers': ['file', 'console'],
            'level': 'DEBUG',
            'propagate': False,
        },
    },
}
```

### 3. Set Up Health Check Endpoint

Add to `views.py`:

```python
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.db import connection

@require_http_methods(["GET"])
def health_check(request):
    """Health check endpoint for load balancer"""
    try:
        # Check database connection
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        
        # Check Redis connection
        from django.core.cache import cache
        cache.set('health_check', True, 1)
        
        return JsonResponse({
            'status': 'healthy',
            'database': 'ok',
            'cache': 'ok'
        })
    except Exception as e:
        return JsonResponse({
            'status': 'unhealthy',
            'error': str(e)
        }, status=503)
```

Add to `urls.py`:

```python
urlpatterns = [
    # ... existing patterns ...
    path('health/', health_check, name='health_check'),
]
```

### 4. Configure Automated Backups

```bash
# Enable daily RDS snapshots (via AWS Console)
# - Backup Retention Period: 30 days
# - Backup Window: 02:00-03:00 UTC
# - Multi-AZ: Enabled

# Create backup script
sudo nano /usr/local/bin/backup-app-data.sh
```

Add the following:

```bash
#!/bin/bash
BACKUP_DIR="/var/backups/rongever"
DATE=$(date +%Y%m%d_%H%M%S)
mkdir -p $BACKUP_DIR

# Backup media files from S3
aws s3 sync s3://rongever-prod-media $BACKUP_DIR/media_$DATE/ \
    --region us-east-1

# Upload to S3 backup bucket
aws s3 sync $BACKUP_DIR/ s3://rongever-backups/ \
    --region us-east-1

# Cleanup old backups (keep last 7 days)
find $BACKUP_DIR -type d -mtime +7 -exec rm -rf {} \;

echo "Backup completed at $(date)" >> /var/log/rongever-backup.log
```

```bash
# Make executable
sudo chmod +x /usr/local/bin/backup-app-data.sh

# Add to crontab
sudo crontab -e

# Add line:
0 3 * * * /usr/local/bin/backup-app-data.sh
```

### 5. Set Up Error Tracking (Sentry)

```python
# In settings.py
import sentry_sdk
from sentry_sdk.integrations.django import DjangoIntegration

sentry_sdk.init(
    dsn="https://your-sentry-dsn@sentry.io/xxx",
    integrations=[DjangoIntegration()],
    traces_sample_rate=0.1,
    send_default_pii=False,
    environment="production"
)
```

---

## Monitoring & Maintenance

### 1. Monitor Application Performance

```bash
# Check Uvicorn processes
sudo supervisorctl status rongever:*

# View logs
sudo tail -f /var/log/rongever/uvicorn-8000.out.log
sudo tail -f /var/log/rongever/uvicorn-8001.out.log
sudo tail -f /var/log/rongever/uvicorn-8002.out.log

# Monitor system resources
htop

# Check Nginx status
sudo systemctl status nginx

# Check database connection
mysql -h your-rds.rds.amazonaws.com -u dbadmin -p -e "SELECT VERSION();"
```

### 2. Monitor WebSocket Connections

```python
# Add to support_chat/consumers.py for monitoring
import logging
logger = logging.getLogger(__name__)

# Log connection metrics
logger.info(f"WebSocket connection established - chat_id={self.chat_id}")
logger.info(f"WebSocket disconnected - chat_id={self.chat_id} code={close_code}")
```

### 3. Database Maintenance

```bash
# Check database size
mysql -h your-rds.rds.amazonaws.com -u dbadmin -p -e \
  "SELECT SUM(data_length + index_length) / 1024 / 1024 as 'Size (MB)' 
   FROM information_schema.tables 
   WHERE table_schema = 'rongever_prod';"

# Optimize tables
python manage.py dbshell <<EOF
OPTIMIZE TABLE support_chat_supportchat;
OPTIMIZE TABLE support_chat_chatmessage;
OPTIMIZE TABLE authentications_customuser;
EOF
```

### 4. Redis Cache Management

```bash
# Check Redis memory usage
redis-cli -h your-elasticache.cache.amazonaws.com INFO memory

# Clear cache if needed
redis-cli -h your-elasticache.cache.amazonaws.com FLUSHALL

# Monitor Redis commands
redis-cli -h your-elasticache.cache.amazonaws.com MONITOR
```

### 5. Disk Space Monitoring

```bash
# Check disk usage
df -h

# Check log file sizes
du -sh /var/log/rongever/*

# Cleanup old logs
find /var/log/rongever -name "*.log" -mtime +30 -delete
```

### 6. Regular Deployment Updates

```bash
# Pull latest changes from Git
cd /var/www/rongever
git pull origin main

# Activate virtual environment
source venv/bin/activate

# Install new dependencies if any
pip install -r requirements.txt

# Run migrations
python manage.py migrate

# Collect static files
python manage.py collectstatic --noinput

# Restart Uvicorn servers
sudo supervisorctl restart rongever:*

# Verify status
sudo supervisorctl status rongever:*
```

---

## Troubleshooting

### Issue: Notifications not reaching admin chat list

**Solution:**
```bash
# Verify Redis connection
redis-cli -h your-elasticache.cache.amazonaws.com ping

# Check Django channel layers setting
python manage.py shell
>>> from django.conf import settings
>>> print(settings.CHANNEL_LAYERS)

# If using InMemoryChannelLayer, change to Redis in settings.py
# CHANNEL_LAYERS should have 'BACKEND': 'channels_redis.core.RedisChannelLayer'
```

### Issue: WebSocket connections failing

**Solution:**
```bash
# Check WebSocket endpoint is accessible
curl -i -N -H "Connection: Upgrade" -H "Upgrade: websocket" \
  https://api.yourdomain.com/ws/admin/chat-list/

# Check Nginx logs
sudo tail -f /var/log/nginx/error.log

# Verify ALB target group health
# AWS Console → Load Balancers → Target Groups → Check health status
```

### Issue: Database connection timeout

**Solution:**
```bash
# Test RDS connectivity
mysql -h your-rds.rds.amazonaws.com -u dbadmin -p -e "SELECT 1;"

# Check security groups
# EC2 security group must allow outbound to RDS security group on port 3306
# RDS security group must allow inbound from EC2 security group

# Check connection in Django
python manage.py shell
>>> from django.db import connection
>>> connection.ensure_connection()
>>> print("Connected successfully")
```

### Issue: S3 media files not accessible

**Solution:**
```bash
# Verify AWS credentials in environment
env | grep AWS

# Check S3 bucket permissions
aws s3 ls s3://rongever-prod-media

# Test upload
aws s3 cp test.txt s3://rongever-prod-media/test.txt

# Check CloudFront distribution if using CDN
# Ensure bucket is properly linked and configured
```

### Issue: High memory usage on EC2

**Solution:**
```bash
# Check what's consuming memory
free -h
ps aux --sort=-%mem | head -20

# Restart Uvicorn if memory leak suspected
sudo supervisorctl restart rongever:*

# Increase Uvicorn worker count carefully
# Edit /etc/supervisor/conf.d/rongever.conf
# Adjust --workers parameter (default: 4)

# Monitor over time
watch -n 1 'free -h'
```

### Issue: Slow API responses

**Solution:**
```bash
# Check application performance
python manage.py shell
>>> from django.db import connection
>>> from django.test.utils import CaptureQueriesContext
>>> with CaptureQueriesContext(connection) as ctx:
...     # Run your query
...     pass
>>> print(f"Queries: {len(ctx)} Time: {sum(q['time'] for q in ctx)}")

# Enable Django Debug Toolbar for local testing
pip install django-debug-toolbar

# Check Nginx request times
sudo tail -f /var/log/nginx/access.log | grep -oP '(?<=rt=)[^ ]*'

# Profile with cProfile
python -m cProfile -s cumulative manage.py runserver
```

### Issue: SSL certificate expiration warning

**Solution:**
```bash
# Check certificate expiration
sudo certbot certificates

# Renew manually if needed
sudo certbot renew --force-renewal

# Ensure auto-renewal is working
sudo systemctl status certbot.timer
sudo systemctl enable certbot.timer
```

---

## Production Deployment Checklist

Before going live, verify: it

- [ ] All environment variables are set correctly in `.env`
- [ ] Database is initialized and migrations are applied
- [ ] Redis cluster is running and accessible
- [ ] S3 buckets are created and properly configured
- [ ] SSL certificates are installed and valid
- [ ] Load balancer is routing traffic correctly
- [ ] Nginx reverse proxy is working
- [ ] All 3 Uvicorn processes are running
- [ ] Health check endpoint returns 200 OK
- [ ] Database backups are configured
- [ ] CloudWatch monitoring is set up
- [ ] Log aggregation is working
- [ ] Error tracking (Sentry) is configured
- [ ] CORS is properly configured
- [ ] Rate limiting is in place
- [ ] Static files are served correctly
- [ ] Media files can be uploaded to S3
- [ ] WebSocket connections work
- [ ] Load testing shows acceptable performance
- [ ] Team is trained on deployment and monitoring

---

## Support and Further Help

For issues or questions:
1. Check application logs: `/var/log/rongever/`
2. Review Django settings in `settings.py`
3. Consult AWS documentation for specific AWS services
4. Contact DevOps team for infrastructure issues
5. Create GitHub issue for application bugs

---

**Last Updated:** January 3, 2026  
**Next Review:** April 2026

