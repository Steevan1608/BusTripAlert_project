from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ('geography', '0004_remove_busstop_uniq_geography_stop_and_more'),
        ('routes', '0005_route_geometry_source_name_route_provenance_name_and_more'),
    ]

    operations = [
        migrations.CreateModel(
            name='TripAlert',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('alert_id', models.CharField(max_length=80, unique=True)),
                ('trip_id', models.CharField(blank=True, default='', max_length=80)),
                ('alert_type', models.CharField(max_length=30)),
                ('message', models.CharField(max_length=500)),
                ('start_time', models.DateTimeField()),
                ('end_time', models.DateTimeField()),
                ('is_active', models.BooleanField(default=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('route', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='alerts', to='routes.route')),
                ('stop', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='alerts', to='geography.busstop')),
                ('trip_schedule', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='alerts', to='routes.tripschedule')),
            ],
            options={
                'ordering': ['-start_time', 'alert_id'],
                'indexes': [models.Index(fields=['is_active', 'start_time'], name='idx_trip_alert_active_start')],
            },
        ),
    ]
