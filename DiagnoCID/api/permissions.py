from rest_framework import permissions


class IsDiagnosticoAuthor(permissions.BasePermission):
    """Permite escrita/exclusão apenas ao médico autor do diagnóstico."""

    message = 'Apenas o médico autor pode alterar ou excluir este diagnóstico.'

    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        return obj.medico_id == getattr(request.user, 'id_medico', None)
