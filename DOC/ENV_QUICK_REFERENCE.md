# Environment Variables Quick Reference

## Setup (One-time)
```bash
cp .env.example .env
nano .env  # Add your actual credentials
```

## Essential Variables for Development

```bash
# Core Django
DEBUG=True
SECRET_KEY=django-insecure-your-key

# Database (MySQL)
DB_NAME=rongever_db
DB_USER=rongever_user
DB_PASSWORD=your_password
DB_HOST=localhost
DB_PORT=3306

# Redis (for Celery & Cache)
REDIS_HOST=127.0.0.1
REDIS_PORT=6379
REDIS_DB=0
REDIS_CACHE_DB=1

# Email (Gmail with App Password)
EMAIL_HOST_USER=your-email@gmail.com
EMAIL_HOST_PASSWORD=your-app-password

# API Keys
IFAX_API_KEY=79FEDE23-8D1F41C3-B0FD-8C682B51E7C4

# Frontend
CORS_ALLOWED_ORIGINS=http://localhost:5173,http://localhost:5174
ALLOWED_HOSTS=localhost,127.0.0.1
```

## Verify Setup
```bash
python manage.py shell
>>> from django.conf import settings
>>> settings.SECRET_KEY  # Should print your value
>>> settings.DATABASES['default']['PASSWORD']  # Should print your DB password
```

## Common Issues

| Problem | Solution |
|---------|----------|
| `KeyError: 'VARIABLE_NAME'` | Add variable to `.env` file |
| Variables not loading | Restart Django server |
| `NoneType` error | Missing required variable in `.env` |
| Database connection failed | Check DB_HOST, DB_USER, DB_PASSWORD in `.env` |
| Email not sending | Check EMAIL_HOST_USER, EMAIL_HOST_PASSWORD, EMAIL_USE_TLS=True |

## Important Notes

⚠️ **NEVER commit `.env` file to Git** - It's in `.gitignore` for a reason

✅ **Share `.env.example`** - It's safe to commit (no secrets)

🔄 **Restart Django after changing `.env`** - `python manage.py runserver`

📝 **For Production** - Use AWS Secrets Manager or similar, NOT `.env` files

## File Locations
- `.env` - Your actual secrets (don't commit)
- `.env.example` - Template for developers (safe to commit)
- `ENVIRONMENT_VARIABLES_GUIDE.md` - Full documentation
- `rongever/settings.py` - Django configuration using environment variables

## Getting Help
See `ENVIRONMENT_VARIABLES_GUIDE.md` for:
- How to get each credential
- Complete variable reference
- Production setup instructions
- Troubleshooting guide
