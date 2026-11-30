"""
Migración 0005 — reconciliación de esquema + recepciones, bloqueo de lotes y conteos.

Contexto: algunas bases locales se crearon con migraciones de una rama anterior
(``0002_detalleordencompra_kitclinico_kititem_and_more`` y ``0003_anulaciones``)
que dejaron:

  * columnas NOT NULL sin valor por defecto que los modelos actuales no conocen
    (p. ej. ``ordencompra.generada_automaticamente``), lo que hace fallar
    cualquier INSERT desde el ORM;
  * la tabla ``inventario_detalleordencompra`` con las líneas históricas de las
    órdenes, que el código actual no leía (las órdenes se veían vacías).

Esta migración es idempotente respecto del esquema de partida:

  1. Da un DEFAULT a las columnas heredadas NOT NULL (no borra columnas ni datos).
  2. Adopta ``inventario_detalleordencompra`` si existe (agrega ``cantidad_recibida``
     y amplía ``costo_unitario`` a 2 decimales) o la crea en una base limpia.
  3. (Migración 0006, en transacción propia) pasa las líneas guardadas como
     lotes "PENDIENTE-OC-*" al modelo de detalle.

En una base limpia el paso 1 no hace nada.
"""
import django.db.models.deletion
from django.db import migrations, models


TABLA_DETALLE = 'inventario_detalleordencompra'

DEFAULTS_POR_TIPO = {
    'boolean': 'false',
    'integer': '0',
    'bigint': '0',
    'smallint': '0',
    'numeric': '0',
    'double precision': '0',
    'text': "''",
    'character varying': "''",
}


def _columnas(cursor, tabla):
    cursor.execute(
        """
        SELECT column_name, is_nullable, column_default, data_type
        FROM information_schema.columns
        WHERE table_schema = current_schema() AND table_name = %s
        """,
        [tabla],
    )
    return {r[0]: {'nullable': r[1] == 'YES', 'default': r[2], 'tipo': r[3]} for r in cursor.fetchall()}


def dar_default_a_columnas_heredadas(apps, schema_editor):
    """Columnas que existen en la BD pero no en el modelo y bloquean los INSERT."""
    if schema_editor.connection.vendor != 'postgresql':
        return
    qn = schema_editor.connection.ops.quote_name
    with schema_editor.connection.cursor() as cursor:
        for modelo in apps.get_app_config('inventario').get_models():
            tabla = modelo._meta.db_table
            columnas_bd = _columnas(cursor, tabla)
            if not columnas_bd:
                continue
            columnas_modelo = {f.column for f in modelo._meta.local_concrete_fields}
            for nombre, info in columnas_bd.items():
                if nombre in columnas_modelo or info['nullable'] or info['default'] is not None:
                    continue
                default = DEFAULTS_POR_TIPO.get(info['tipo'])
                if default is None:
                    # Tipo no previsto: se permite NULL para no bloquear los INSERT
                    cursor.execute(f'ALTER TABLE {qn(tabla)} ALTER COLUMN {qn(nombre)} DROP NOT NULL')
                else:
                    cursor.execute(f'ALTER TABLE {qn(tabla)} ALTER COLUMN {qn(nombre)} SET DEFAULT {default}')


def crear_o_adoptar_detalle(apps, schema_editor):
    Detalle = apps.get_model('inventario', 'DetalleOrdenCompra')
    tablas = schema_editor.connection.introspection.table_names()
    if TABLA_DETALLE not in tablas:
        schema_editor.create_model(Detalle)
        return
    # La tabla heredada ya tiene orden_id, producto_id, cantidad, costo_unitario, lote_recibido_id
    with schema_editor.connection.cursor() as cursor:
        cols = _columnas(cursor, TABLA_DETALLE)
        if 'cantidad_recibida' not in cols:
            cursor.execute(
                f'ALTER TABLE {TABLA_DETALLE} ADD COLUMN cantidad_recibida integer NOT NULL DEFAULT 0 '
                f'CHECK (cantidad_recibida >= 0)'
            )
        cursor.execute(f'ALTER TABLE {TABLA_DETALLE} ALTER COLUMN costo_unitario TYPE numeric(12,2)')
        if 'lote_recibido_id' not in cols:
            cursor.execute(f'ALTER TABLE {TABLA_DETALLE} ADD COLUMN lote_recibido_id bigint NULL '
                           f'REFERENCES inventario_lote(id) DEFERRABLE INITIALLY DEFERRED')


class Migration(migrations.Migration):

    dependencies = [
        ('inventario', '0004_registroauditoria'),
    ]

    operations = [
        migrations.RunPython(dar_default_a_columnas_heredadas, migrations.RunPython.noop),

        migrations.AddField(
            model_name='lote',
            name='bloqueado',
            field=models.BooleanField(db_index=True, default=False),
        ),
        migrations.AddField(
            model_name='lote',
            name='bloqueado_por',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='lotes_bloqueados', to='inventario.perfilusuario'),
        ),
        migrations.AddField(
            model_name='lote',
            name='fecha_bloqueo',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='lote',
            name='motivo_bloqueo',
            field=models.TextField(blank=True, null=True),
        ),
        migrations.AlterField(
            model_name='ordencompra',
            name='estado',
            field=models.CharField(choices=[('borrador', 'Borrador'), ('enviada', 'Enviada'), ('parcial', 'Recibida parcialmente'), ('recibida', 'Recibida'), ('cancelada', 'Cancelada')], default='borrador', max_length=20),
        ),

        # Detalle de orden: se declara en el estado y la tabla se crea o se adopta
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.CreateModel(
                    name='DetalleOrdenCompra',
                    fields=[
                        ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                        ('cantidad', models.PositiveIntegerField()),
                        ('cantidad_recibida', models.PositiveIntegerField(default=0)),
                        ('costo_unitario', models.DecimalField(decimal_places=2, default=0, max_digits=12)),
                        ('lote_recibido', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='+', to='inventario.lote')),
                        ('orden', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='detalles', to='inventario.ordencompra')),
                        ('producto', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='lineas_compra', to='inventario.producto')),
                    ],
                    options={'ordering': ['id']},
                ),
            ],
            database_operations=[],
        ),
        migrations.RunPython(crear_o_adoptar_detalle, migrations.RunPython.noop),

        migrations.CreateModel(
            name='ConteoFisico',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('cantidad_sistema', models.IntegerField(help_text='Stock del sistema al momento del conteo')),
                ('cantidad_contada', models.PositiveIntegerField()),
                ('motivo', models.TextField()),
                ('fecha_conteo', models.DateTimeField(auto_now_add=True)),
                ('estado', models.CharField(choices=[('PENDIENTE', 'Pendiente de aprobación'), ('APROBADO', 'Aprobado'), ('RECHAZADO', 'Rechazado')], db_index=True, default='PENDIENTE', max_length=10)),
                ('fecha_revision', models.DateTimeField(blank=True, null=True)),
                ('comentario_revision', models.TextField(blank=True, default='')),
                ('cantidad_ajustada', models.IntegerField(blank=True, null=True)),
                ('contado_por', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='conteos_realizados', to='inventario.perfilusuario')),
                ('lote', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='conteos', to='inventario.lote')),
                ('revisado_por', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='conteos_revisados', to='inventario.perfilusuario')),
            ],
            options={'ordering': ['-fecha_conteo']},
        ),
        migrations.CreateModel(
            name='EventoLote',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('tipo', models.CharField(choices=[('BLOQUEO', 'Bloqueo'), ('DESBLOQUEO', 'Desbloqueo'), ('RETIRO', 'Retiro de lote')], max_length=20)),
                ('motivo', models.TextField()),
                ('fecha', models.DateTimeField(auto_now_add=True)),
                ('lote', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='eventos', to='inventario.lote')),
                ('usuario', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='eventos_lote', to='inventario.perfilusuario')),
            ],
            options={'ordering': ['-fecha']},
        ),
        migrations.CreateModel(
            name='RecepcionCompra',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('clave', models.CharField(max_length=64, unique=True)),
                ('fecha', models.DateTimeField(auto_now_add=True)),
                ('observacion', models.TextField(blank=True, default='')),
                ('orden', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='recepciones', to='inventario.ordencompra')),
                ('usuario', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='recepciones', to='inventario.perfilusuario')),
            ],
            options={'ordering': ['-fecha']},
        ),
        migrations.CreateModel(
            name='RecepcionLinea',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('cantidad', models.PositiveIntegerField()),
                ('detalle', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='recepciones', to='inventario.detalleordencompra')),
                ('lote', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='recepciones', to='inventario.lote')),
                ('recepcion', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='lineas', to='inventario.recepcioncompra')),
            ],
        ),

    ]
