from django.db import migrations


def create_group(apps, schema_editor):
    apps.get_model('auth', 'Group').objects.get_or_create(name='Owner')


class Migration(migrations.Migration):
    dependencies = [('rentals', '0001_initial'), ('auth', '0001_initial')]
    operations = [migrations.RunPython(create_group, migrations.RunPython.noop)]
