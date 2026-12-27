import uuid
import django.contrib.auth.models
import django.contrib.auth.validators
import django.db.models.deletion
import django.db.models.functions.text
import django.utils.timezone
from django.db import migrations, models

class Migration(migrations.Migration):
    initial = True
    dependencies = [("auth", "0012_alter_user_first_name_max_length")]
    operations = [
        migrations.CreateModel(name="User", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("password", models.CharField(max_length=128, verbose_name="password")),
            ("last_login", models.DateTimeField(blank=True, null=True, verbose_name="last login")),
            ("is_superuser", models.BooleanField(default=False, verbose_name="superuser status", help_text="Designates that this user has all permissions without explicitly assigning them.")),
            ("username", models.CharField(max_length=150, unique=True, verbose_name="username", help_text="Required. 150 characters or fewer. Letters, digits and @/./+/-/_ only.", error_messages={"unique":"A user with that username already exists."}, validators=[django.contrib.auth.validators.UnicodeUsernameValidator()])),
            ("first_name", models.CharField(blank=True, max_length=150, verbose_name="first name")),
            ("last_name", models.CharField(blank=True, max_length=150, verbose_name="last name")),
            ("email", models.EmailField(max_length=254)),
            ("is_staff", models.BooleanField(default=False, verbose_name="staff status", help_text="Designates whether the user can log into this admin site.")),
            ("is_active", models.BooleanField(default=True, verbose_name="active", help_text="Designates whether this user should be treated as active. Unselect this instead of deleting accounts.")),
            ("date_joined", models.DateTimeField(default=django.utils.timezone.now, verbose_name="date joined")),
            ("verified_at", models.DateTimeField(blank=True, null=True)),
            ("alerts_enabled", models.BooleanField(default=False)),
            ("unsubscribe_nonce", models.UUIDField(default=uuid.uuid4, editable=False)),
            ("groups", models.ManyToManyField(blank=True, related_name="user_set", related_query_name="user", to="auth.group", verbose_name="groups", help_text="The groups this user belongs to. A user will get all permissions granted to each of their groups.")),
            ("user_permissions", models.ManyToManyField(blank=True, related_name="user_set", related_query_name="user", to="auth.permission", verbose_name="user permissions", help_text="Specific permissions for this user.")),
        ], managers=[("objects", django.contrib.auth.models.UserManager())], options={"constraints": [models.UniqueConstraint(django.db.models.functions.text.Lower("email"), name="account_email_canonical_unique")]}),
        migrations.CreateModel(name="SavedJob", fields=[("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),("job_id",models.BigIntegerField()),("created_at",models.DateTimeField(auto_now_add=True)),("user",models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,to="accounts.user"))],options={"constraints":[models.UniqueConstraint(fields=("user","job_id"),name="saved_job_unique")]}),
        migrations.CreateModel(name="SavedSearch",fields=[("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),("name",models.CharField(max_length=120)),("parameters",models.JSONField()),("created_at",models.DateTimeField(auto_now_add=True)),("alerts_enabled",models.BooleanField(default=False)),("user",models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,to="accounts.user"))]),
    ]
