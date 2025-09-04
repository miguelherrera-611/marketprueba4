from django.contrib import admin
from .models import Producto, Categoria, PerfilUsuario, Carrito, ItemCarrito


@admin.register(Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    list_display = ['nombre', 'descripcion', 'activo', 'fecha_creacion']
    list_filter = ['activo', 'fecha_creacion']
    search_fields = ['nombre']


@admin.register(Producto)
class ProductoAdmin(admin.ModelAdmin):
    list_display = ['nombre', 'categoria', 'precio', 'precio_oferta', 'stock', 'estado', 'destacado']
    list_filter = ['categoria', 'estado', 'destacado', 'fecha_creacion']
    search_fields = ['nombre', 'descripcion']
    list_editable = ['precio', 'stock', 'destacado']


@admin.register(PerfilUsuario)
class PerfilUsuarioAdmin(admin.ModelAdmin):
    list_display = ['usuario', 'tipo_usuario', 'telefono', 'fecha_registro']
    list_filter = ['tipo_usuario', 'fecha_registro']
    search_fields = ['usuario__username', 'usuario__email']


class ItemCarritoInline(admin.TabularInline):
    model = ItemCarrito
    extra = 0
    readonly_fields = ['fecha_agregado']


@admin.register(Carrito)
class CarritoAdmin(admin.ModelAdmin):
    list_display = ['usuario', 'total_items', 'total_precio', 'fecha_creacion', 'fecha_actualizacion']
    list_filter = ['fecha_creacion', 'fecha_actualizacion']
    search_fields = ['usuario__username', 'usuario__email']
    readonly_fields = ['fecha_creacion', 'fecha_actualizacion']
    inlines = [ItemCarritoInline]

    def total_items(self, obj):
        return obj.total_items()

    total_items.short_description = 'Total Items'

    def total_precio(self, obj):
        return f'${obj.total_precio()}'

    total_precio.short_description = 'Total Precio'


@admin.register(ItemCarrito)
class ItemCarritoAdmin(admin.ModelAdmin):
    list_display = ['carrito', 'producto', 'cantidad', 'subtotal', 'fecha_agregado']
    list_filter = ['fecha_agregado', 'producto__categoria']
    search_fields = ['carrito__usuario__username', 'producto__nombre']
    readonly_fields = ['fecha_agregado']

    def subtotal(self, obj):
        return f'${obj.subtotal()}'

    subtotal.short_description = 'Subtotal'