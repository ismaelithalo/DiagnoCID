from django.db import models


class Medico(models.Model):
    id_medico = models.AutoField(
        primary_key=True,
    )

    username = models.CharField(
        max_length=150,
        unique=True,
        null=False,
        blank=False,
    )

    nome_completo = models.CharField(
        max_length=150,
        null=False,
        blank=False,
    )

    email = models.EmailField(
        max_length=254,
        unique=True,
        null=False,
        blank=False,
    )

    password_hash = models.CharField(
        max_length=128,
        null=False,
        blank=False,
    )

    crm = models.CharField(
        max_length=20,
        unique=True,
        null=False,
        blank=False,
    )

    especialidade = models.CharField(
        max_length=100,
        null=False,
        blank=False,
    )

    ativo = models.BooleanField(
        default=True,
        null=False,
    )

    criado_em = models.DateTimeField(
        auto_now_add=True,
        null=False,
    )

    @property
    def is_authenticated(self):
        return True

    def __str__(self):
        return f"{self.nome_completo} - CRM {self.crm}"


class Paciente(models.Model):
    SEXO_CHOICES = [
        ('M', 'Masculino'),
        ('F', 'Feminino'),
        ('I', 'Intersexo'),
    ]

    id_paciente = models.AutoField(
        primary_key=True,
    )

    nome_completo = models.CharField(
        max_length=150,
        null=False,
        blank=False,
    )

    cpf = models.CharField(
        max_length=11,
        unique=True,
        null=False,
        blank=False,
    )

    data_nascimento = models.DateField(
        null=False,
        blank=False,
    )

    sexo_biologico = models.CharField(
        max_length=1,
        choices=SEXO_CHOICES,
        null=False,
        blank=False,
    )

    criado_em = models.DateTimeField(
        auto_now_add=True,
        null=False,
    )

    def __str__(self):
        return f"{self.nome_completo} ({self.cpf})"


class CodigoCID(models.Model):
    id_cid = models.AutoField(
        primary_key=True,
    )

    codigo = models.CharField(
        max_length=20,
        unique=True,
        null=False,
        blank=False,
    )

    titulo_pt = models.CharField(
        max_length=255,
        null=False,
        blank=False,
    )

    definicao_pt = models.TextField(
        null=True,
        blank=True,
    )

    uri_oms = models.URLField(
        max_length=500,
        null=False,
        blank=False,
    )

    sincronizado_em = models.DateTimeField(
        auto_now=True,
        null=False,
    )

    def __str__(self):
        return f"{self.codigo} - {self.titulo_pt}"


class Diagnostico(models.Model):
    STATUS_CHOICES = [
        ('INVESTIGACAO', 'Em investigação'),
        ('CONFIRMADO', 'Confirmado'),
        ('DESCARTADO', 'Descartado'),
    ]

    id_diagnostico = models.AutoField(
        primary_key=True,
    )

    medico = models.ForeignKey(
        Medico,
        on_delete=models.PROTECT,
        db_column='id_medico',
        null=False,
        blank=False,
    )

    paciente = models.ForeignKey(
        Paciente,
        on_delete=models.PROTECT,
        db_column='id_paciente',
        null=False,
        blank=False,
    )

    cid = models.ForeignKey(
        CodigoCID,
        on_delete=models.PROTECT,
        db_column='id_cid',
        null=False,
        blank=False,
    )

    sintomas_relatados = models.TextField(
        null=False,
        blank=False,
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='INVESTIGACAO',
        null=False,
        blank=False,
    )

    observacoes = models.TextField(
        null=True,
        blank=True,
    )

    criado_em = models.DateTimeField(
        auto_now_add=True,
        null=False,
    )

    atualizado_em = models.DateTimeField(
        auto_now=True,
        null=False,
    )

    def __str__(self):
        return f"Diagnóstico #{self.id_diagnostico} - {self.paciente.nome_completo} ({self.get_status_display()})"

