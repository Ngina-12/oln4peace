"""
Per-view maintenance mode.

Lets you take individual pages down for maintenance (a clean 302 redirect
to a "Be Right Back" page) without putting the whole site behind
maintenance mode, and toggle it via an environment variable on Render
instead of a code deploy.

--------------------------------------------------------------------
Set MAINTENANCE_MODE_VIEWS in your environment as a comma-separated
list of page keys, e.g. on Render:

    MAINTENANCE_MODE_VIEWS=music,companion-workbooks

Then decorate any view with @maintenance_mode('music') using that same
key. Leave the env var unset/empty and nothing is affected.
--------------------------------------------------------------------
"""
import os
from functools import wraps

from django.shortcuts import redirect


def _get_maintenance_pages():
    """Re-read the env var on every call so a Render env var change
    takes effect without restarting the dyno (Render does restart on
    env var change anyway, but this keeps it correct either way)."""
    raw = os.environ.get('MAINTENANCE_MODE_VIEWS', '')
    return {key.strip().lower() for key in raw.split(',') if key.strip()}


def maintenance_mode(page_key, redirect_to='maintenance'):
    """
    Decorator: 302-redirects to the `redirect_to` URL name if `page_key`
    is currently listed in MAINTENANCE_MODE_VIEWS.

    Usage:
        @maintenance_mode('music')
        @ratelimit(key=get_client_ip, rate='80/m', block=True)
        def music_page(request):
            ...

    Put @maintenance_mode ABOVE @ratelimit (i.e. outermost) so a page in
    maintenance mode redirects immediately, before it ever counts
    against that view's rate limit.
    """
    def decorator(view_func):
        @wraps(view_func)
        def wrapped(request, *args, **kwargs):
            if page_key.lower() in _get_maintenance_pages():
                return redirect(redirect_to)
            return view_func(request, *args, **kwargs)
        return wrapped
    return decorator