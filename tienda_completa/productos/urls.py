from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

# Router para API REST
router = DefaultRouter()
router.register(r'productos', views.ProductoViewSet)
router.register(r'categorias', views.CategoriaViewSet)

urlpatterns = [
    # Páginas web
    path('', views.home, name='home'),
    path('login/', views.login_view, name='login'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('logout/', views.logout_view, name='logout'),

    # AJAX para admin
    path('ajax/crear-producto/', views.crear_producto, name='crear_producto'),
    path('ajax/eliminar-producto/<int:producto_id>/', views.eliminar_producto, name='eliminar_producto'),

    # Carrito
    path('carrito/', views.ver_carrito, name='ver_carrito'),
    path('ajax/carrito/agregar/', views.agregar_al_carrito, name='agregar_al_carrito'),

    # API REST
    path('api/', include(router.urls)),
    path('api/mi-perfil/', views.mi_perfil, name='mi_perfil'),
    path('api/carrito-info/', views.carrito_info, name='carrito_info'),
    path('api/estadisticas/', views.estadisticas_publicas, name='estadisticas_publicas'),
    path('api-auth/', include('rest_framework.urls')),
]