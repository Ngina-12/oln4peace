# context_processors.py
def device_type(request):
    """
    Makes 'device_type' available in every template.
    """
    user_agent = request.user_agent
    
    if user_agent.is_mobile:
        return {'device_type': 'mobile'}
    elif user_agent.is_tablet:
        return {'device_type': 'tablet'}
    else:
        return {'device_type': 'desktop'}