from audit.models import AuditLog


class AuditMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if request.user.is_authenticated and request.method in ['POST', 'PUT', 'DELETE']:
            ip = self.get_client_ip(request)
            try:
                AuditLog.objects.create(
                    user=request.user,
                    action=request.method,
                    model_name='HTTP',
                    object_id='',
                    description=f"{request.method} {request.path}",
                    ip_address=ip,
                )
            except Exception:
                pass
        return response

    def get_client_ip(self, request):
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            return x_forwarded_for.split(',')[0]
        return request.META.get('REMOTE_ADDR')
