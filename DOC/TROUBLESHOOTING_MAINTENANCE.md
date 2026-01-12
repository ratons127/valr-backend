# AWS Deployment - Troubleshooting & Maintenance Guide

## Quick Troubleshooting

### 🔴 Application won't start

```bash
# Check supervisor status
sudo supervisorctl status rongever:*

# View Uvicorn logs
sudo tail -100 /var/log/rongever/uvicorn-8000.out.log
sudo tail -100 /var/log/rongever/uvicorn-8000.err.log

# Test Django
cd /var/www/rongever
source venv/bin/activate
python manage.py check

# Test database connection
python manage.py shell
>>> from django.db import connection
>>> connection.ensure_connection()
```

### 🔴 WebSocket not working

```bash
# Check if services are running
sudo supervisorctl status rongever:*

# Test WebSocket connection
curl -i -N -H "Connection: Upgrade" -H "Upgrade: websocket" \
  https://api.yourdomain.com/ws/admin/chat-list/

# Check Nginx logs
sudo tail -50 /var/log/nginx/error.log

# Verify Redis
redis-cli -h your-redis.cache.amazonaws.com ping

# Check settings.py for Redis config
grep -A5 "CHANNEL_LAYERS" settings.py
```

### 🔴 Notifications not reaching admin

```bash
# Test Redis connection in Django shell
cd /var/www/rongever && source venv/bin/activate
python manage.py shell

>>> from django.core.cache import cache
>>> cache.set('test', 'value')
>>> cache.get('test')
'value'

# Check channel layer
>>> from channels.layers import get_channel_layer
>>> import asyncio
>>> channel_layer = get_channel_layer()
>>> asyncio.run(channel_layer.send('test_channel', {'type': 'test'}))

# If fails, check settings.py CHANNEL_LAYERS configuration
```

### 🔴 Database connection timeout

```bash
# Check RDS endpoint
aws rds describe-db-instances --query "DBInstances[0].Endpoint"

# Test connection manually
mysql -h your-rds.amazonaws.com -u dbadmin -p -e "SELECT 1;"

# Check security groups
aws ec2 describe-security-groups --query "SecurityGroups[?GroupName=='default']"

# Verify EC2 can reach RDS
nc -zv your-rds.amazonaws.com 3306

# Check Django database settings
python manage.py shell
>>> from django.db import connection
>>> connection.ensure_connection()
>>> print("✓ Connection successful")
```

### 🔴 S3 upload fails

```bash
# Test AWS credentials
aws s3 ls s3://your-bucket

# Check IAM permissions
aws iam get-user

# Test S3 upload
aws s3 cp /tmp/test.txt s3://your-bucket/test.txt

# Check Django settings
python manage.py shell
>>> from django.conf import settings
>>> print(settings.AWS_STORAGE_BUCKET_NAME)
>>> print(settings.AWS_S3_REGION_NAME)
```

### 🔴 High CPU/Memory usage

```bash
# Check system resources
free -h
df -h
top -b -n 1 | head -20

# Find process using most resources
ps aux --sort=-%cpu | head -5
ps aux --sort=-%mem | head -5

# Check if Uvicorn workers are too many
sudo supervisorctl status rongever:*

# Check for memory leaks in application logs
grep -i "memory\|leak" /var/log/rongever/*.log

# Restart services
sudo supervisorctl restart rongever:*

# Monitor after restart
watch -n 1 'free -h && echo "---" && ps aux | grep uvicorn | wc -l'
```

### 🔴 Slow API responses

```bash
# Check Nginx timing
sudo tail -20 /var/log/nginx/access.log | grep -oP 'upstream_response_time \K[^ ]*'

# Profile Django
python manage.py shell
>>> from django.db import connection, reset_queries
>>> from django.conf import settings
>>> settings.DEBUG = True
>>> from django.test.utils import CaptureQueriesContext
>>> with CaptureQueriesContext(connection) as ctx:
...     # Run your code here
...     pass
>>> print(f"Queries: {len(ctx)}, Time: {sum(q['time'] for q in ctx)}")

# Check for N+1 queries
grep "SELECT" /var/log/rongever/*.log | wc -l

# Monitor database performance
mysql -h your-rds.amazonaws.com -u dbadmin -p -e "SHOW PROCESSLIST;"
```

### 🔴 SSL certificate errors

```bash
# Check certificate expiration
sudo certbot certificates

# Manual renewal
sudo certbot renew --force-renewal

# Check ACM certificate if using AWS
aws acm describe-certificate --certificate-arn arn:aws:acm:...

# Verify Nginx SSL config
sudo nginx -t

# Check certificate validity
openssl x509 -in /etc/letsencrypt/live/api.yourdomain.com/fullchain.pem -text -noout
```

---

## Regular Maintenance Tasks

### 📅 Daily

```bash
# Check application status
sudo supervisorctl status rongever:*

# Monitor disk space
df -h | grep -v tmpfs

# Check error logs for issues
grep ERROR /var/log/rongever/*.log
grep "Traceback" /var/log/rongever/*.log
```

### 📅 Weekly

```bash
# Database optimization
mysql -h your-rds.amazonaws.com -u dbadmin -p -e "
  OPTIMIZE TABLE support_chat_supportchat;
  OPTIMIZE TABLE support_chat_chatmessage;
  ANALYZE TABLE authentications_customuser;
"

# Check database size
mysql -h your-rds.amazonaws.com -u dbadmin -p -e "
  SELECT SUM(data_length + index_length) / 1024 / 1024 as 'Size (MB)'
  FROM information_schema.tables
  WHERE table_schema = 'rongever_prod';
"

# Review access logs
sudo tail -1000 /var/log/nginx/access.log | grep "500\|502\|503\|504"

# Check backup status
ls -lh /var/backups/rongever/ | head -10
```

### 📅 Monthly

```bash
# Security updates
sudo apt update
sudo apt upgrade -y

# Rotate SSL certificates (if using Let's Encrypt)
sudo certbot renew

# Review and rotate AWS credentials
aws iam list-access-keys

# Check CloudWatch logs for anomalies
aws cloudwatch list-metrics --namespace "AWS/EC2"

# Database full backup
mysqldump -h your-rds.amazonaws.com -u dbadmin -p \
  rongever_prod > backup-$(date +%Y%m%d).sql

# Upload backup to S3
aws s3 cp backup-*.sql s3://rongever-backups/
```

### 📅 Quarterly

```bash
# Security audit
aws accessanalyzer validate-policy

# Rotate all passwords and keys
# 1. Generate new RDS password
# 2. Generate new AWS IAM access keys
# 3. Update RDS master password
# 4. Update environment variables
# 5. Restart services

# Review and update security groups
aws ec2 describe-security-groups

# Update application dependencies
pip install --upgrade pip
pip install -U -r requirements.txt

# Test disaster recovery procedures
# Practice database restoration
# Practice from backup
```

---

## Performance Optimization

### Database Query Optimization

```python
# In Django shell or in your views

# ❌ Bad - N+1 queries
chats = SupportChat.objects.all()
for chat in chats:
    print(chat.user.email)  # Query for each user

# ✅ Good - Use select_related
chats = SupportChat.objects.select_related('user').all()
for chat in chats:
    print(chat.user.email)  # No additional queries

# ✅ Good - Use prefetch_related for reverse relations
chats = SupportChat.objects.prefetch_related('messages').all()
for chat in chats:
    for msg in chat.messages.all():  # No additional queries
        print(msg.content)
```

### Redis Caching

```python
# Add to views.py

from django.core.cache import cache
from django.views.decorators.cache import cache_page

# Cache for 1 hour
@cache_page(60 * 60)
def get_active_chats(request):
    chats = SupportChat.objects.filter(status='open')
    return Response(ChatSerializer(chats, many=True).data)

# Manual cache
def get_user_profile(user_id):
    cache_key = f'user_profile_{user_id}'
    profile = cache.get(cache_key)
    
    if profile is None:
        profile = UserProfile.objects.get(user_id=user_id)
        cache.set(cache_key, profile, 60 * 60)  # Cache 1 hour
    
    return profile
```

### Nginx Caching

```nginx
# In Nginx config

# Cache static files
location /static/ {
    alias /var/www/rongever/staticfiles/;
    expires 30d;
    add_header Cache-Control "public, immutable";
}

# Gzip compression
gzip on;
gzip_types text/plain text/css application/json application/javascript;
gzip_min_length 1000;
gzip_level 6;

# Buffer optimization
client_body_buffer_size 128k;
client_max_body_size 100m;
```

### Uvicorn Optimization

```bash
# In supervisor config

# Increase workers (default: 4)
# Rule: workers = (2 × CPU cores) + 1
# For t3.medium (1 vCPU): 3 workers
# For t3.large (2 vCPU): 5 workers

# Increase timeout
--timeout 120
```

---

## Monitoring & Alerts

### CloudWatch Monitoring

```bash
# Create CPU alarm
aws cloudwatch put-metric-alarm \
  --alarm-name rongever-cpu-high \
  --alarm-description "Alert if CPU > 80%" \
  --metric-name CPUUtilization \
  --namespace AWS/EC2 \
  --statistic Average \
  --period 300 \
  --threshold 80 \
  --comparison-operator GreaterThanThreshold \
  --alarm-actions arn:aws:sns:us-east-1:xxx:your-sns-topic

# Create memory alarm (requires agent)
aws cloudwatch put-metric-alarm \
  --alarm-name rongever-memory-high \
  --alarm-description "Alert if memory > 85%" \
  --metric-name MemoryUtilization \
  --namespace CWAgent \
  --statistic Average \
  --period 300 \
  --threshold 85 \
  --comparison-operator GreaterThanThreshold
```

### Application Monitoring with Sentry

```python
# In settings.py

import sentry_sdk
from sentry_sdk.integrations.django import DjangoIntegration
from sentry_sdk.integrations.redis import RedisIntegration

sentry_sdk.init(
    dsn="https://xxxxx@sentry.io/xxxxx",
    integrations=[
        DjangoIntegration(),
        RedisIntegration(),
    ],
    traces_sample_rate=0.1,
    send_default_pii=False,
    environment="production"
)
```

### Log Aggregation with CloudWatch

```bash
# Install CloudWatch agent
wget https://s3.amazonaws.com/amazoncloudwatch-agent/amazon_linux/amd64/latest/amazon-cloudwatch-agent.zip
unzip amazon-cloudwatch-agent.zip
sudo ./install.sh

# Configure agent
sudo nano /opt/aws/amazon-cloudwatch-agent/etc/amazon-cloudwatch-agent.json
```

---

## Backup & Recovery

### Automated Backup Script

```bash
#!/bin/bash
# /usr/local/bin/backup-rongever.sh

BACKUP_DIR="/var/backups/rongever"
DATE=$(date +%Y%m%d_%H%M%S)
RETENTION_DAYS=30

mkdir -p $BACKUP_DIR

# Backup database
echo "Backing up database..."
mysqldump -h ${DB_HOST} -u ${DB_USER} -p${DB_PASSWORD} \
  ${DB_NAME} > $BACKUP_DIR/db_${DATE}.sql

# Compress
gzip $BACKUP_DIR/db_${DATE}.sql

# Upload to S3
aws s3 cp $BACKUP_DIR/db_${DATE}.sql.gz \
  s3://rongever-backups/db/

# Backup S3 media files
echo "Backing up S3 media..."
aws s3 sync s3://rongever-prod-media $BACKUP_DIR/media_${DATE}/

# Cleanup old backups (older than 30 days)
find $BACKUP_DIR -type f -mtime +${RETENTION_DAYS} -delete
find $BACKUP_DIR -type d -mtime +${RETENTION_DAYS} -delete

echo "Backup completed at $(date)" >> /var/log/rongever-backup.log
```

```bash
# Add to crontab
sudo crontab -e

# Backup daily at 3 AM
0 3 * * * /usr/local/bin/backup-rongever.sh
```

### Restore from Backup

```bash
# List backups
aws s3 ls s3://rongever-backups/db/

# Download backup
aws s3 cp s3://rongever-backups/db/db_20240115_030000.sql.gz ./

# Decompress
gunzip db_20240115_030000.sql.gz

# Restore
mysql -h your-rds.amazonaws.com -u dbadmin -p rongever_prod < db_20240115_030000.sql

# Verify
mysql -h your-rds.amazonaws.com -u dbadmin -p -e "SELECT COUNT(*) FROM rongever_prod.support_chat_supportchat;"
```

---

## Scaling Guide

### When to Scale

| Metric | Threshold | Action |
|--------|-----------|--------|
| CPU Usage | > 70% consistently | Add Uvicorn workers or larger instance |
| Memory | > 85% | Increase instance size |
| Response Time | > 2 seconds | Optimize queries or add caching |
| Database Connections | > 80 | Increase RDS instance |
| Disk Space | > 80% | Clean up or expand volume |

### Scaling Steps

```bash
# 1. Add more Uvicorn workers
# Edit /etc/supervisor/conf.d/rongever.conf
# Change --workers from 4 to 8
# sudo supervisorctl reread && sudo supervisorctl update

# 2. Add more EC2 instances
# In AWS Console:
# - Launch new instance with same AMI
# - Add to target group
# - Test before removing old instance

# 3. Scale database (RDS)
# - Create read replica
# - Increase instance class (requires downtime)

# 4. Enable auto-scaling
# AWS Console → EC2 → Auto Scaling Groups → Create ASG
```

---

## Security Checklist

- [ ] SSH key stored securely
- [ ] Security groups restrict access appropriately
- [ ] Database password rotated
- [ ] AWS credentials rotated
- [ ] SSL certificates valid
- [ ] DEBUG=False in production
- [ ] SECRET_KEY rotated
- [ ] Firewall rules reviewed
- [ ] Backup tested
- [ ] Monitoring alerts configured
- [ ] CloudTrail enabled
- [ ] MFA enabled for AWS console

---

## Emergency Contacts

- AWS Support: https://console.aws.amazon.com/support
- Django Documentation: https://docs.djangoproject.com
- Channels Documentation: https://channels.readthedocs.io
- Redis Documentation: https://redis.io/documentation

---

For complete deployment guide, see: AWS_DEPLOYMENT_GUIDE.md
