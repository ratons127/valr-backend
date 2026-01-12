import jwt
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.conf import settings
from channels.middleware import BaseMiddleware
from channels.db import database_sync_to_async
from urllib.parse import parse_qs
import logging

logger = logging.getLogger(__name__)


@database_sync_to_async
def get_user_from_token(token):
    """Get user from JWT token"""
    try:
        # Get User model (imported here to avoid Django setup issues)
        User = get_user_model()
        
        # Decode JWT token
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=['HS256'])
        # Log payload keys only (avoid logging full token or sensitive claims)
        logger.debug(f"Decoded JWT payload keys: {list(payload.keys())}")
        user_id = payload.get('user_id')
        
        if user_id:
            try:
                user = User.objects.get(id=user_id)
                logger.debug(f"JWT resolved to user id={user_id}")
                return user
            except Exception:
                logger.debug(f"JWT user_id {user_id} not found in DB")
    except (jwt.ExpiredSignatureError, jwt.InvalidTokenError, Exception) as e:
        logger.warning(f"Token authentication failed: {e}")
        pass
    
    return AnonymousUser()


class JWTAuthMiddleware(BaseMiddleware):
    """
    Custom middleware to authenticate WebSocket connections using JWT tokens
    """
    
    async def __call__(self, scope, receive, send):
        query_params = parse_qs(scope["query_string"].decode())
        token = None

        if "Authorization" in query_params:
            auth_header = query_params["Authorization"][0]
            if auth_header.startswith("Bearer "):
                token = auth_header.split(" ")[1]

        elif "token" in query_params:
            token = query_params["token"][0]
        
        else:
            # Headers come in as a list of (name, value) pairs with bytes.
            # Iterate to find an Authorization header if present.
            headers = scope.get("headers", []) or []
            for name, value in headers:
                try:
                    if name.lower() == b'authorization':
                        auth_header = value.decode()
                        if auth_header.startswith("Bearer "):
                            token = auth_header.split(" ")[1]
                            break
                except Exception:
                    # ignore decode errors and continue
                    continue
        
        # Log handshake details for easier debugging of 403/handshake issues
        try:
            origin = None
            for name, value in scope.get('headers', []):
                if name == b'origin':
                    origin = value.decode()
                    break
        except Exception:
            origin = None
        logger.debug(f"WS handshake - path={scope.get('path')} host={scope.get('headers')} origin={origin} token_present={'yes' if token else 'no'}")
        
        # Authenticate user
        if token:
            user = await get_user_from_token(token)
            scope["user"] = user
            if getattr(user, 'is_anonymous', True):
                logger.info("JWT token could not be resolved to a user; connection will be anonymous")
        else:
            logger.info("No JWT token found in websocket handshake; connection will be anonymous")
            scope["user"] = AnonymousUser()
        
        return await super().__call__(scope, receive, send)


def JWTAuthMiddlewareStack(inner):
    """
    Middleware stack that includes JWT authentication
    """
    return JWTAuthMiddleware(inner)