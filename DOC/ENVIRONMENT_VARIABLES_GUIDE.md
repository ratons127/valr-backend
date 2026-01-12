# Environment Variables & Credentials Management Guide

## Overview
This guide explains how to manage sensitive credentials and environment variables for the Rongever application.

## What Are Environment Variables?

Environment variables are dynamic values that affect the processes or programs running on a computer. They're essential for:
- **Security**: Not storing credentials in source code
- **Flexibility**: Switching configurations between development, testing, and production
- **DevOps**: Easy deployment across different environments without code changes

## File Structure

```
.env.example         ← Template showing all required variables (commit to Git)
.env                ← Actual environment file (NEVER commit to Git)
.gitignore          ← Prevents .env from being committed
```

## Setup Instructions

### 1. Create Local `.env` File

```bash
# Copy the example file
cp .env.example .env

# Edit the .env file with your actual values
nano .env  # or use your preferred editor
```

### 2. Environment Variables Reference

#### Core Django Settings
```
DEBUG=False                                  # Set to True only in development
SECRET_KEY=your-random-secret-key           # Generate new one for production
```

#### Database Configuration
```
DB_ENGINE=django.db.backends.mysql
DB_NAME=rongever_db
DB_USER=rongever_user
DB_PASSWORD=your-secure-password
DB_HOST=localhost
DB_PORT=3306
```

#### Redis Configuration
```
REDIS_HOST=127.0.0.1
REDIS_PORT=6379
REDIS_DB=0
REDIS_CACHE_DB=1
```

#### Celery Configuration
```
CELERY_BROKER_URL=redis://127.0.0.1:6379/0
CELERY_RESULT_BACKEND=redis://127.0.0.1:6379/1
CELERY_TIMEZONE=Asia/Dhaka
```

#### Email Configuration
```
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_HOST_USER=your-email@gmail.com
EMAIL_HOST_PASSWORD=your-app-password    # NOT your Gmail password, use App Password
```

#### API Keys
```
IFAX_API_KEY=79FEDE23-8D1F41C3-B0FD-8C682B51E7C4
STRIPE_SECRET_KEY=sk_test_your_key
STRIPE_PUBLIC_KEY=pk_test_your_key
STRIPE_WEBHOOK_SECRET=whsec_your_webhook_secret
GOOGLE_API_KEY=your-google-api-key
```

#### Firebase Configuration
```
FIREBASE_CREDENTIALS_PATH=path/to/firebase-service-account.json
```

#### AWS Configuration (For Production)
```
AWS_ACCESS_KEY_ID=your-aws-access-key
AWS_SECRET_ACCESS_KEY=your-aws-secret-key
AWS_STORAGE_BUCKET_NAME=your-bucket-name
AWS_S3_REGION_NAME=us-east-1
```

#### CORS & Security
```
CORS_ALLOWED_ORIGINS=http://localhost:5173,http://localhost:5174
ALLOWED_HOSTS=localhost,127.0.0.1,yourdomain.com
SECURE_SSL_REDIRECT=False                  # True in production
SESSION_COOKIE_SECURE=False                # True in production
CSRF_COOKIE_SECURE=False                   # True in production
```

## Important Security Notes

⚠️ **NEVER:**
- Commit `.env` file to Git
- Share `.env` file with anyone
- Store production credentials in `.env.example`
- Use weak passwords or default credentials
- Commit Firebase service account keys

✅ **ALWAYS:**
- Keep `.env` in `.gitignore` (already configured)
- Use strong, unique passwords
- Generate new `SECRET_KEY` for production: `python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"`
- Rotate credentials periodically
- Use environment-specific `.env` files (`.env.production`, `.env.test`)
- Use AWS Secrets Manager or similar for production

## Getting Credentials

### Gmail App Password
1. Enable 2-Factor Authentication on your Gmail account
2. Go to [Google Account Security](https://myaccount.google.com/security)
3. Find "App passwords" section
4. Select Mail and Device
5. Copy the generated 16-character password to `.env`

### AWS Credentials
1. Go to AWS Console → IAM
2. Create new Access Key
3. Store the credentials in `.env`
4. Keep only what's needed for your app

### Stripe Keys
1. Log into [Stripe Dashboard](https://dashboard.stripe.com)
2. Go to Developers → API Keys
3. Copy Secret Key and Public Key to `.env`

### Firebase Service Account
1. Go to Firebase Console → Project Settings
2. Service Accounts tab
3. Generate new private key
4. Save as JSON file and reference path in `FIREBASE_CREDENTIALS_PATH`

## Docker & Environment Variables

### Local Development
```bash
# Docker Compose reads .env automatically
docker-compose up
```

### Production (AWS/EC2)
```bash
# Use AWS Systems Manager Parameter Store or Secrets Manager
# Or create .env on server before deployment
```

## Testing Your Setup

```bash
# Verify environment variables are loaded correctly
python manage.py shell

# Inside Python shell:
>>> from django.conf import settings
>>> settings.SECRET_KEY           # Should print your key
>>> settings.DATABASES['default']  # Should show DB credentials
>>> settings.EMAIL_HOST_USER       # Should show email
```

## Troubleshooting

### Variables Not Loading?
- Ensure `.env` file is in root directory (same as `manage.py`)
- Check for typos in variable names
- Verify `.env` file has Unix line endings (LF, not CRLF)
- Restart Django: `python manage.py runserver`

### "NoneType" Error?
- Variable probably missing from `.env` file
- Add it to `.env` and try again
- Check `settings.py` for fallback defaults

### Production Issues?
- Verify all variables are set on server
- Use: `export VAR_NAME=value` to set in shell
- Add to `/etc/environment` for permanent system-wide variables
- Use Docker environment: `docker run -e VAR_NAME=value ...`

## Related Files
- [AWS_DEPLOYMENT_COMPLETE_GUIDE.md](AWS_DEPLOYMENT_COMPLETE_GUIDE.md) - Full AWS setup with credentials management
- [DOCKER_CICD_SETUP.md](DOCKER_CICD_SETUP.md) - Docker and CI/CD configuration
- [.env.example](.env.example) - Template with all available variables
- [rongever/settings.py](rongever/settings.py) - Django settings using environment variables
