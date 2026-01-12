# Environment Variables Configuration Guide

## Overview
This document explains all environment variables needed for deployment to AWS.

## File Location
Create `.env` file in the root directory:
```
/var/www/rongever/.env
```

## Required Environment Variables

### Django Configuration

#### SECRET_KEY
- **Description**: Django secret key for encryption
- **Value**: Generate a random 50+ character string
- **Command to generate**:
  ```python
  python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
  ```
- **Example**:
  ```env
  SECRET_KEY=7n&d_v6j@k#$%^&*()_+-=[]{}|;:,.<>?/~`!@#$%^&*()_+-=
  ```
- **Security**: Change for each environment (dev, staging, production)

#### DEBUG
- **Description**: Django debug mode
- **Values**: 
  - `True` for development
  - `False` for production
- **Important**: Must be `False` in production
- **Example**:
  ```env
  DEBUG=False
  ```

#### ALLOWED_HOSTS
- **Description**: List of domain names/IPs allowed to serve the application
- **Format**: Comma-separated values
- **Example**:
  ```env
  ALLOWED_HOSTS=api.yourdomain.com,yourdomain.com,www.yourdomain.com,127.0.0.1
  ```
- **AWS ALB DNS**: Include ALB DNS name during testing
  ```env
  ALLOWED_HOSTS=api.yourdomain.com,rongever-prod-alb-123456.us-east-1.elb.amazonaws.com
  ```

---

### Database Configuration (RDS)

#### DB_ENGINE
- **Description**: Database engine
- **Value**: `django.db.backends.mysql` (always)
- **Example**:
  ```env
  DB_ENGINE=django.db.backends.mysql
  ```

#### DB_NAME
- **Description**: Database name in RDS
- **Example**:
  ```env
  DB_NAME=rongever_prod
  ```
- **Note**: Create this database in RDS first

#### DB_USER
- **Description**: RDS master username
- **Example**:
  ```env
  DB_USER=dbadmin
  ```
- **Security**: Use strong, unique username

#### DB_PASSWORD
- **Description**: RDS master password
- **Example**:
  ```env
  DB_PASSWORD=Str0ng!P@ssw0rd#2024
  ```
- **Security**: 
  - Minimum 16 characters
  - Include uppercase, lowercase, numbers, special characters
  - Store securely (AWS Secrets Manager recommended)

#### DB_HOST
- **Description**: RDS endpoint
- **Format**: `{database-name}.{region}.rds.amazonaws.com`
- **Example**:
  ```env
  DB_HOST=rongever-prod-db.us-east-1.rds.amazonaws.com
  ```
- **How to find**:
  1. Go to AWS Console → RDS → Databases
  2. Click on your database
  3. Copy "Endpoint" value (without port)

#### DB_PORT
- **Description**: RDS port
- **Value**: `3306` (MySQL default)
- **Example**:
  ```env
  DB_PORT=3306
  ```

---

### Redis Configuration (ElastiCache)

#### REDIS_HOST
- **Description**: ElastiCache Redis endpoint
- **Format**: `{cluster-name}.{id}.{region}.cache.amazonaws.com`
- **Example**:
  ```env
  REDIS_HOST=rongever-redis.abc123def.ng.0001.use1.cache.amazonaws.com
  ```
- **How to find**:
  1. Go to AWS Console → ElastiCache → Clusters
  2. Click on your Redis cluster
  3. Copy "Primary Endpoint" (without port)

#### REDIS_PORT
- **Description**: Redis port
- **Value**: `6379` (Redis default)
- **Example**:
  ```env
  REDIS_PORT=6379
  ```

#### REDIS_PASSWORD (Optional)
- **Description**: Redis password (if enabled)
- **Example**:
  ```env
  REDIS_PASSWORD=YourRedisPassword123
  ```
- **Note**: Only if you enabled AUTH in ElastiCache

---

### AWS S3 Configuration

#### AWS_ACCESS_KEY_ID
- **Description**: IAM user access key
- **How to create**:
  1. AWS Console → IAM → Users → Select user
  2. Security credentials tab
  3. Create Access Key
- **Example**:
  ```env
  AWS_ACCESS_KEY_ID=AKIAIOSFODNN7EXAMPLE
  ```
- **Security**: Rotate regularly

#### AWS_SECRET_ACCESS_KEY
- **Description**: IAM user secret access key
- **Example**:
  ```env
  AWS_SECRET_ACCESS_KEY=wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY
  ```
- **Security**: 
  - Never commit to Git
  - Store in AWS Secrets Manager
  - Rotate every 90 days

#### AWS_STORAGE_BUCKET_NAME
- **Description**: S3 bucket for media files
- **Example**:
  ```env
  AWS_STORAGE_BUCKET_NAME=rongever-prod-media
  ```
- **Note**: Bucket must exist in S3

#### AWS_S3_REGION_NAME
- **Description**: AWS region for S3
- **Example**:
  ```env
  AWS_S3_REGION_NAME=us-east-1
  ```
- **Common values**: 
  - `us-east-1` (N. Virginia)
  - `eu-west-1` (Ireland)
  - `ap-south-1` (Mumbai)

#### AWS_S3_CUSTOM_DOMAIN (Optional)
- **Description**: Custom domain for S3/CloudFront
- **Example**:
  ```env
  AWS_S3_CUSTOM_DOMAIN=cdn.yourdomain.com
  ```
- **Note**: Only needed if using CloudFront CDN

---

### Email Configuration

#### EMAIL_BACKEND
- **Description**: Email backend
- **Value**: `django.core.mail.backends.smtp.EmailBackend`
- **Example**:
  ```env
  EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
  ```

#### EMAIL_HOST
- **Description**: SMTP server
- **Example for Gmail**:
  ```env
  EMAIL_HOST=smtp.gmail.com
  ```
- **Other options**:
  - AWS SES: `email-smtp.{region}.amazonaws.com`
  - SendGrid: `smtp.sendgrid.net`

#### EMAIL_PORT
- **Description**: SMTP port
- **Common values**:
  - `587` (TLS, most common)
  - `465` (SSL)
- **Example**:
  ```env
  EMAIL_PORT=587
  ```

#### EMAIL_HOST_USER
- **Description**: SMTP username/email
- **Example for Gmail**:
  ```env
  EMAIL_HOST_USER=your-email@gmail.com
  ```
- **Note**: For Gmail, use App Password, not account password

#### EMAIL_HOST_PASSWORD
- **Description**: SMTP password
- **Example**:
  ```env
  EMAIL_HOST_PASSWORD=your-app-specific-password
  ```
- **Security**: Use app-specific password, not main password

#### EMAIL_USE_TLS
- **Description**: Use TLS encryption
- **Value**: `True` or `False`
- **Example**:
  ```env
  EMAIL_USE_TLS=True
  ```

---

### Firebase Configuration (Optional)

#### FIREBASE_CREDENTIALS_PATH
- **Description**: Path to Firebase service account JSON
- **Example**:
  ```env
  FIREBASE_CREDENTIALS_PATH=/var/www/rongever/firebase-credentials.json
  ```
- **Setup**:
  1. Download Firebase service account JSON from Firebase Console
  2. Place in project root
  3. Set file path here
- **Security**: Add to `.gitignore`

---

### Logging Configuration

#### LOG_LEVEL
- **Description**: Logging level
- **Values**: `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`
- **Example**:
  ```env
  LOG_LEVEL=INFO
  ```
- **Production**: Use `WARNING` or `ERROR`
- **Development**: Use `DEBUG` or `INFO`

---

## Complete Production .env Template

```env
# ============================================
# DJANGO CONFIGURATION
# ============================================
SECRET_KEY=generate-a-50-character-random-string-here
DEBUG=False
ALLOWED_HOSTS=api.yourdomain.com,yourdomain.com,*.yourdomain.com

# ============================================
# DATABASE (RDS)
# ============================================
DB_ENGINE=django.db.backends.mysql
DB_NAME=rongever_prod
DB_USER=dbadmin
DB_PASSWORD=your-strong-password-here
DB_HOST=rongever-prod-db.us-east-1.rds.amazonaws.com
DB_PORT=3306

# ============================================
# REDIS (ElastiCache)
# ============================================
REDIS_HOST=rongever-redis.abc123.ng.0001.use1.cache.amazonaws.com
REDIS_PORT=6379
# REDIS_PASSWORD=optional-password

# ============================================
# AWS S3
# ============================================
AWS_ACCESS_KEY_ID=AKIAIOSFODNN7EXAMPLE
AWS_SECRET_ACCESS_KEY=wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY
AWS_STORAGE_BUCKET_NAME=rongever-prod-media
AWS_S3_REGION_NAME=us-east-1
AWS_S3_CUSTOM_DOMAIN=cdn.yourdomain.com

# ============================================
# EMAIL
# ============================================
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_HOST_USER=your-email@gmail.com
EMAIL_HOST_PASSWORD=your-app-password
EMAIL_USE_TLS=True

# ============================================
# FIREBASE (Optional)
# ============================================
FIREBASE_CREDENTIALS_PATH=/var/www/rongever/firebase-credentials.json

# ============================================
# LOGGING
# ============================================
LOG_LEVEL=INFO
```

---

## How to Set Environment Variables in Django

In your `settings.py`:

```python
import os
from pathlib import Path
import environ

# Initialize environ
env = environ.Env()
BASE_DIR = Path(__file__).resolve().parent.parent
environ.Env.read_env(BASE_DIR / '.env')

# Use variables
SECRET_KEY = env('SECRET_KEY')
DEBUG = env.bool('DEBUG', default=False)
ALLOWED_HOSTS = env('ALLOWED_HOSTS', default='').split(',')

# Database
DATABASES = {
    'default': {
        'ENGINE': env('DB_ENGINE', default='django.db.backends.sqlite3'),
        'NAME': env('DB_NAME', default=BASE_DIR / 'db.sqlite3'),
        'USER': env('DB_USER', default=''),
        'PASSWORD': env('DB_PASSWORD', default=''),
        'HOST': env('DB_HOST', default=''),
        'PORT': env('DB_PORT', default='3306'),
    }
}

# Redis
REDIS_HOST = env('REDIS_HOST', default='localhost')
REDIS_PORT = env.int('REDIS_PORT', default=6379)

CHANNEL_LAYERS = {
    'default': {
        'BACKEND': 'channels_redis.core.RedisChannelLayer',
        'CONFIG': {
            "hosts": [(REDIS_HOST, REDIS_PORT)],
        },
    },
}

# S3
AWS_ACCESS_KEY_ID = env('AWS_ACCESS_KEY_ID', default='')
AWS_SECRET_ACCESS_KEY = env('AWS_SECRET_ACCESS_KEY', default='')
AWS_STORAGE_BUCKET_NAME = env('AWS_STORAGE_BUCKET_NAME', default='')
AWS_S3_REGION_NAME = env('AWS_S3_REGION_NAME', default='us-east-1')
```

---

## Security Best Practices

1. **Never commit `.env` to Git**
   ```bash
   # Add to .gitignore
   echo ".env" >> .gitignore
   ```

2. **Use AWS Secrets Manager for production**
   ```python
   # In settings.py
   import json
   import boto3
   
   secrets_client = boto3.client('secretsmanager')
   secret_response = secrets_client.get_secret_value(SecretId='rongever/prod')
   secrets = json.loads(secret_response['SecretString'])
   SECRET_KEY = secrets['SECRET_KEY']
   ```

3. **Rotate credentials regularly**
   - AWS access keys: Every 90 days
   - Database passwords: Every 90 days
   - API keys: As needed

4. **Use IAM roles instead of access keys when possible**
   - Attach IAM role to EC2 instance
   - Don't store long-term credentials

5. **Enable MFA for AWS console access**

6. **Monitor CloudTrail for unauthorized access**

---

## Testing Environment Variables

```bash
# Test in Django shell
python manage.py shell
>>> import os
>>> os.getenv('SECRET_KEY')
>>> from django.conf import settings
>>> settings.DATABASES['default']['HOST']
```

---

## Common Issues

| Issue | Cause | Solution |
|-------|-------|----------|
| "SECRET_KEY not found" | .env file missing | Create .env with all variables |
| Database connection error | Wrong DB_HOST or security group | Verify RDS endpoint and SG rules |
| S3 upload fails | Invalid AWS credentials | Regenerate IAM access keys |
| Redis connection timeout | Wrong REDIS_HOST | Copy exact endpoint from AWS |
| Email not sending | Wrong SMTP credentials | Use app-specific password for Gmail |

---

For more details, see AWS_DEPLOYMENT_GUIDE.md

