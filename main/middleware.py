class RealIpMiddleware:
    """
    Render passes the real user IP in the HTTP_X_FORWARDED_FOR header.
    This middleware extracts it and overwrites the default 127.0.0.1 
    so django-ratelimit can accurately count requests per user.
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            # The first IP in the comma-separated list is the real client IP
            ip = x_forwarded_for.split(',')[0].strip()
            request.META['REMOTE_ADDR'] = ip
            
        return self.get_response(request)