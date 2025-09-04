from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.core.paginator import Paginator
from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, IsAdminUser
import json

from .models import Producto, Categoria, PerfilUsuario, Carrito, ItemCarrito
from .serializers import (
    ProductoSerializer, ProductoListSerializer,
    CategoriaSerializer, PerfilUsuarioSerializer
)


# ====================== VISTAS WEB ======================

def home(request):
    """Página principal - accesible para todos"""
    productos_destacados = Producto.objects.filter(
        destacado=True,
        estado='disponible'
    ).select_related('categoria')[:6]

    categorias = Categoria.objects.filter(activo=True)

    context = {
        'productos_destacados': productos_destacados,
        'categorias': categorias,
    }
    return render(request, 'home.html', context)


def login_view(request):
    """Vista de login"""
    if request.user.is_authenticated:
        return redirect('dashboard')

    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')

        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            messages.success(request, f'¡Bienvenido, {user.first_name or user.username}!')
            return redirect('dashboard')
        else:
            messages.error(request, 'Usuario o contraseña incorrectos')

    return render(request, 'login.html')


@login_required
def dashboard(request):
    """Dashboard principal - diferente vista según el tipo de usuario"""
    try:
        perfil = request.user.perfilusuario
    except PerfilUsuario.DoesNotExist:
        perfil = PerfilUsuario.objects.create(usuario=request.user)

    # Asegurar que el carrito exista
    carrito, created = Carrito.objects.get_or_create(usuario=request.user)

    es_admin = request.user.is_superuser or perfil.tipo_usuario == 'admin'

    if es_admin:
        # Vista de administrador
        productos = Producto.objects.select_related('categoria', 'creado_por').order_by('-fecha_creacion')
        total_productos = productos.count()
        productos_disponibles = productos.filter(estado='disponible').count()
        productos_agotados = productos.filter(stock=0).count()
        categorias = Categoria.objects.all()

        context = {
            'es_admin': True,
            'productos': productos[:10],  # Últimos 10
            'total_productos': total_productos,
            'productos_disponibles': productos_disponibles,
            'productos_agotados': productos_agotados,
            'categorias': categorias,
            'perfil': perfil,
        }
        return render(request, 'dashboard_admin.html', context)
    else:
        # Vista de cliente
        productos = Producto.objects.filter(
            estado='disponible'
        ).select_related('categoria').order_by('-fecha_creacion')

        # Paginación
        paginator = Paginator(productos, 12)
        page_number = request.GET.get('page')
        productos_paginados = paginator.get_page(page_number)

        categorias = Categoria.objects.filter(activo=True)
        categoria_filtro = request.GET.get('categoria')

        if categoria_filtro:
            productos_paginados = productos.filter(categoria_id=categoria_filtro)

        context = {
            'es_admin': False,
            'productos': productos_paginados,
            'categorias': categorias,
            'categoria_seleccionada': categoria_filtro,
            'perfil': perfil,
            'carrito': carrito,
        }
        return render(request, 'dashboard_cliente.html', context)


def logout_view(request):
    """Cerrar sesión"""
    logout(request)
    messages.success(request, 'Sesión cerrada correctamente')
    return redirect('home')


# ====================== FUNCIONES DE AYUDA ======================

def es_admin(user):
    """Verifica si el usuario es administrador"""
    if not user.is_authenticated:
        return False
    try:
        perfil = user.perfilusuario
        return user.is_superuser or perfil.tipo_usuario == 'admin'
    except PerfilUsuario.DoesNotExist:
        return user.is_superuser


# ====================== VISTAS AJAX PARA ADMIN ======================

@login_required
@user_passes_test(es_admin)
@csrf_exempt
def crear_producto(request):
    """Crear producto vía AJAX"""
    if request.method == 'POST':
        try:
            data = json.loads(request.body)

            producto = Producto.objects.create(
                nombre=data.get('nombre'),
                descripcion=data.get('descripcion'),
                precio=data.get('precio'),
                precio_oferta=data.get('precio_oferta') if data.get('precio_oferta') else None,
                categoria_id=data.get('categoria_id'),
                stock=data.get('stock', 0),
                estado=data.get('estado', 'disponible'),
                destacado=data.get('destacado', False),
                creado_por=request.user
            )

            return JsonResponse({
                'success': True,
                'message': 'Producto creado exitosamente',
                'producto_id': producto.id
            })
        except Exception as e:
            return JsonResponse({
                'success': False,
                'message': f'Error: {str(e)}'
            })

    return JsonResponse({'success': False, 'message': 'Método no permitido'})


@login_required
@user_passes_test(es_admin)
@csrf_exempt
def eliminar_producto(request, producto_id):
    """Eliminar producto vía AJAX"""
    if request.method == 'DELETE':
        try:
            producto = get_object_or_404(Producto, id=producto_id)
            nombre = producto.nombre
            producto.delete()

            return JsonResponse({
                'success': True,
                'message': f'Producto "{nombre}" eliminado exitosamente'
            })
        except Exception as e:
            return JsonResponse({
                'success': False,
                'message': f'Error: {str(e)}'
            })

    return JsonResponse({'success': False, 'message': 'Método no permitido'})


# ====================== VISTAS DEL CARRITO ======================

@login_required
@csrf_exempt
def agregar_al_carrito(request):
    """Agregar producto al carrito vía AJAX"""
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            producto_id = data.get('producto_id')
            cantidad = int(data.get('cantidad', 1))

            producto = get_object_or_404(Producto, id=producto_id, estado='disponible')

            # Verificar stock
            if cantidad > producto.stock:
                return JsonResponse({
                    'success': False,
                    'message': f'Solo hay {producto.stock} unidades disponibles'
                })

            # Obtener o crear carrito
            carrito, created = Carrito.objects.get_or_create(usuario=request.user)

            # Obtener o crear item del carrito
            item, item_created = ItemCarrito.objects.get_or_create(
                carrito=carrito,
                producto=producto,
                defaults={'cantidad': cantidad}
            )

            if not item_created:
                # Si el item ya existe, aumentar la cantidad
                nueva_cantidad = item.cantidad + cantidad
                if nueva_cantidad > producto.stock:
                    return JsonResponse({
                        'success': False,
                        'message': f'Solo puedes agregar {producto.stock - item.cantidad} unidades más'
                    })
                item.cantidad = nueva_cantidad
                item.save()

            return JsonResponse({
                'success': True,
                'message': f'{producto.nombre} agregado al carrito',
                'carrito_items': carrito.total_items(),
                'carrito_total': float(carrito.total_precio())
            })

        except Exception as e:
            return JsonResponse({
                'success': False,
                'message': f'Error: {str(e)}'
            })

    return JsonResponse({'success': False, 'message': 'Método no permitido'})


@login_required
def ver_carrito(request):
    """Vista para mostrar el carrito completo"""
    carrito, created = Carrito.objects.get_or_create(usuario=request.user)
    items = carrito.items.select_related('producto').all()

    context = {
        'carrito': carrito,
        'items': items,
    }
    return render(request, 'carrito.html', context)


# ====================== API REST ======================

class ProductoViewSet(viewsets.ModelViewSet):
    """API REST para productos con permisos diferenciados"""
    queryset = Producto.objects.select_related('categoria', 'creado_por').all()

    def get_serializer_class(self):
        if self.action == 'list':
            return ProductoListSerializer
        return ProductoSerializer

    def get_permissions(self):
        """Permisos: clientes solo pueden ver, admins pueden todo"""
        if self.action in ['list', 'retrieve']:
            permission_classes = [IsAuthenticated]
        else:
            permission_classes = [IsAdminUser]
        return [permission() for permission in permission_classes]

    def get_queryset(self):
        queryset = super().get_queryset()

        # Filtrar por estado si es cliente
        if not self.request.user.is_superuser:
            try:
                perfil = self.request.user.perfilusuario
                if perfil.tipo_usuario != 'admin':
                    queryset = queryset.filter(estado='disponible')
            except PerfilUsuario.DoesNotExist:
                queryset = queryset.filter(estado='disponible')

        # Filtros opcionales
        categoria = self.request.query_params.get('categoria')
        if categoria:
            queryset = queryset.filter(categoria_id=categoria)

        destacado = self.request.query_params.get('destacado')
        if destacado:
            queryset = queryset.filter(destacado=True)

        return queryset

    @action(detail=False, methods=['get'])
    def destacados(self, request):
        """Endpoint para productos destacados"""
        productos = self.get_queryset().filter(destacado=True, estado='disponible')[:6]
        serializer = ProductoListSerializer(productos, many=True)
        return Response(serializer.data)


class CategoriaViewSet(viewsets.ModelViewSet):
    """API REST para categorías"""
    queryset = Categoria.objects.all()
    serializer_class = CategoriaSerializer

    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            permission_classes = [IsAuthenticated]
        else:
            permission_classes = [IsAdminUser]
        return [permission() for permission in permission_classes]

    def get_queryset(self):
        queryset = super().get_queryset()

        # Solo mostrar categorías activas a los clientes
        if not self.request.user.is_superuser:
            try:
                perfil = self.request.user.perfilusuario
                if perfil.tipo_usuario != 'admin':
                    queryset = queryset.filter(activo=True)
            except PerfilUsuario.DoesNotExist:
                queryset = queryset.filter(activo=True)

        return queryset


# ====================== API ENDPOINTS ======================

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def mi_perfil(request):
    """Obtener perfil del usuario actual"""
    try:
        perfil = request.user.perfilusuario
    except PerfilUsuario.DoesNotExist:
        perfil = PerfilUsuario.objects.create(usuario=request.user)

    serializer = PerfilUsuarioSerializer(perfil)
    return Response(serializer.data)


@api_view(['GET'])
def estadisticas_publicas(request):
    """Estadísticas públicas de la tienda"""
    total_productos = Producto.objects.filter(estado='disponible').count()
    total_categorias = Categoria.objects.filter(activo=True).count()

    return Response({
        'total_productos': total_productos,
        'total_categorias': total_categorias,
        'productos_destacados': Producto.objects.filter(destacado=True, estado='disponible').count()
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def carrito_info(request):
    """Información del carrito del usuario actual"""
    try:
        carrito = request.user.carrito
        return Response({
            'total_items': carrito.total_items(),
            'total_precio': carrito.total_precio()
        })
    except Carrito.DoesNotExist:
        carrito = Carrito.objects.create(usuario=request.user)
        return Response({
            'total_items': 0,
            'total_precio': 0
        })