"""Serializers do Django REST Framework para comunicação com o frontend."""

from django.contrib.auth.hashers import make_password
from rest_framework import serializers

from .models import (
    Alocacao,
    AulaAgendada,
    Curso,
    CursoDisciplina,
    DiagnosticoInviabilidade,
    Disciplina,
    Disponibilidade,
    ExecucaoGeracao,
    PeriodoAula,
    PeriodoLetivo,
    PreferenciaDisciplina,
    Professor,
    ProfessorDisciplina,
    Slot,
    Turma,
    Usuario,
)


class UsuarioSerializer(serializers.ModelSerializer):
    """Serializa usuários mantendo a senha protegida (write-only)."""

    senha = serializers.CharField(write_only=True, required=False)

    class Meta:
        model = Usuario
        fields = ["id", "email", "papel", "ativo", "senha"]

    def create(self, validated_data: dict) -> Usuario:
        senha = validated_data.pop("senha", "")
        validated_data["senha_hash"] = make_password(senha)
        return super().create(validated_data)

    def update(self, instance: Usuario, validated_data: dict) -> Usuario:
        senha = validated_data.pop("senha", None)
        if senha is not None:
            validated_data["senha_hash"] = make_password(senha)
        return super().update(instance, validated_data)


class DisciplinaSerializer(serializers.ModelSerializer):
    cursos = serializers.SerializerMethodField()
    professores_habilitados = serializers.SerializerMethodField()

    class Meta:
        model = Disciplina
        fields = ["id", "nome", "cursos", "professores_habilitados"]

    def get_cursos(self, obj: Disciplina) -> list[dict]:
        vinculos = CursoDisciplina.objects.filter(disciplina=obj).select_related("curso")
        return [
            {
                "curso_id": v.curso_id,
                "curso_nome": v.curso.nome,
                "serie": v.serie,
                "aulas_semana": v.aulas_semana,
            }
            for v in vinculos
        ]

    def get_professores_habilitados(self, obj: Disciplina) -> list[dict]:
        profs = obj.professores.select_related("usuario").all()
        return [
            {
                "id": p.id,
                "matricula": p.matricula,
                "email": p.usuario.email,
            }
            for p in profs
        ]


class ProfessorSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(source="usuario.email", read_only=True)
    disciplinas_nomes = serializers.SerializerMethodField()

    class Meta:
        model = Professor
        fields = ["id", "usuario", "email", "matricula", "disciplinas", "disciplinas_nomes"]

    def get_disciplinas_nomes(self, obj: Professor) -> list[str]:
        return list(obj.disciplinas.values_list("nome", flat=True))


class ProfessorDisciplinaSerializer(serializers.ModelSerializer):
    professor_nome = serializers.CharField(source="professor.usuario.email", read_only=True)
    disciplina_nome = serializers.CharField(source="disciplina.nome", read_only=True)

    class Meta:
        model = ProfessorDisciplina
        fields = ["id", "professor", "professor_nome", "disciplina", "disciplina_nome"]


class PeriodoLetivoSerializer(serializers.ModelSerializer):
    class Meta:
        model = PeriodoLetivo
        fields = ["id", "rotulo", "data_inicio", "data_fim", "ativo"]


class CursoSerializer(serializers.ModelSerializer):
    nivel_ensino_label = serializers.CharField(source="get_nivel_ensino_display", read_only=True)
    total_turmas = serializers.SerializerMethodField()
    disciplinas_vinculadas = serializers.SerializerMethodField()

    class Meta:
        model = Curso
        fields = [
            "id",
            "nome",
            "nivel_ensino",
            "nivel_ensino_label",
            "total_turmas",
            "disciplinas_vinculadas",
        ]

    def get_total_turmas(self, obj: Curso) -> int:
        return Turma.objects.filter(curso=obj).count()

    def get_disciplinas_vinculadas(self, obj: Curso) -> list[dict]:
        vinculos = CursoDisciplina.objects.filter(curso=obj).select_related("disciplina")
        return [
            {
                "id": v.id,
                "disciplina_id": v.disciplina_id,
                "disciplina_nome": v.disciplina.nome,
                "serie": v.serie,
                "aulas_semana": v.aulas_semana,
            }
            for v in vinculos
        ]


class CursoDisciplinaSerializer(serializers.ModelSerializer):
    curso_nome = serializers.CharField(source="curso.nome", read_only=True)
    disciplina_nome = serializers.CharField(source="disciplina.nome", read_only=True)

    class Meta:
        model = CursoDisciplina
        fields = [
            "id",
            "curso",
            "curso_nome",
            "disciplina",
            "disciplina_nome",
            "serie",
            "aulas_semana",
        ]


class TurmaSerializer(serializers.ModelSerializer):
    curso_nome = serializers.CharField(source="curso.nome", read_only=True)
    periodo_letivo_rotulo = serializers.CharField(source="periodo_letivo.rotulo", read_only=True)
    carga_alocada = serializers.SerializerMethodField()
    slots_disponiveis = serializers.SerializerMethodField()

    class Meta:
        model = Turma
        fields = [
            "id",
            "curso",
            "curso_nome",
            "periodo_letivo",
            "periodo_letivo_rotulo",
            "serie",
            "identificador",
            "turno",
            "qtd_alunos",
            "carga_alocada",
            "slots_disponiveis",
        ]

    def get_carga_alocada(self, obj: Turma) -> int:
        return obj.carga_semanal_alocada()

    def get_slots_disponiveis(self, obj: Turma) -> int:
        return obj.slots_turno_count()


class PeriodoAulaSerializer(serializers.ModelSerializer):
    class Meta:
        model = PeriodoAula
        fields = "__all__"

    def validate(self, attrs: dict) -> dict:
        instancia = PeriodoAula(**attrs)
        if self.instance is not None:
            instancia.pk = self.instance.pk
        instancia.clean()
        return attrs


class SlotSerializer(serializers.ModelSerializer):
    class Meta:
        model = Slot
        fields = "__all__"


class DisponibilidadeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Disponibilidade
        fields = "__all__"


class AlocacaoSerializer(serializers.ModelSerializer):
    turma_nome = serializers.SerializerMethodField()
    disciplina_nome = serializers.CharField(source="disciplina.nome", read_only=True)
    professor_nome = serializers.CharField(source="professor.usuario.email", read_only=True)
    avisos_carga = serializers.SerializerMethodField()

    class Meta:
        model = Alocacao
        fields = [
            "id",
            "turma",
            "turma_nome",
            "disciplina",
            "disciplina_nome",
            "professor",
            "professor_nome",
            "aulas_semana",
            "avisos_carga",
        ]

    def get_turma_nome(self, obj: Alocacao) -> str:
        return str(obj.turma)

    def _calcular_avisos(self, turma: Turma, professor: Professor, aulas_semana: int, instancia_id: int | None = None) -> list[str]:
        avisos: list[str] = []

        carga_turma_atual = turma.carga_semanal_alocada(ignorar_alocacao_id=instancia_id)
        nova_carga_turma = carga_turma_atual + int(aulas_semana or 0)
        slots_turma = turma.slots_turno_count()
        if slots_turma > 0 and nova_carga_turma > slots_turma:
            avisos.append(
                f"Carga da turma excede os horários do turno ({nova_carga_turma}h alocadas de {slots_turma} slots disponíveis)."
            )

        periodo_id = turma.periodo_letivo_id
        carga_prof_atual = professor.carga_semanal_alocada(
            periodo_letivo_id=periodo_id,
            ignorar_alocacao_id=instancia_id,
        )
        nova_carga_prof = carga_prof_atual + int(aulas_semana or 0)
        slots_prof = professor.slots_disponiveis_count(periodo_letivo_id=periodo_id)
        if slots_prof > 0 and nova_carga_prof > slots_prof:
            avisos.append(
                f"Carga do professor excede sua disponibilidade no período ({nova_carga_prof}h alocadas de {slots_prof} slots disponíveis)."
            )

        return avisos

    def get_avisos_carga(self, obj: Alocacao) -> list[str]:
        return self._calcular_avisos(
            turma=obj.turma,
            professor=obj.professor,
            aulas_semana=obj.aulas_semana,
            instancia_id=obj.pk,
        )

    def validate(self, attrs: dict) -> dict:
        turma = attrs.get("turma") or (self.instance.turma if self.instance else None)
        professor = attrs.get("professor") or (self.instance.professor if self.instance else None)
        aulas_semana = attrs.get("aulas_semana") if "aulas_semana" in attrs else (self.instance.aulas_semana if self.instance else 0)

        if turma and professor and aulas_semana:
            instancia_id = self.instance.pk if self.instance else None
            avisos = self._calcular_avisos(turma, professor, aulas_semana, instancia_id=instancia_id)
            if avisos:
                self.context["avisos_carga"] = avisos
        return attrs


class PreferenciaDisciplinaSerializer(serializers.ModelSerializer):
    class Meta:
        model = PreferenciaDisciplina
        fields = "__all__"


class DiagnosticoInviabilidadeSerializer(serializers.ModelSerializer):
    class Meta:
        model = DiagnosticoInviabilidade
        fields = "__all__"


class AulaAgendadaSerializer(serializers.ModelSerializer):
    class Meta:
        model = AulaAgendada
        fields = "__all__"


class ExecucaoGeracaoSerializer(serializers.ModelSerializer):
    aulas_agendadas = AulaAgendadaSerializer(many=True, read_only=True)
    diagnosticos = DiagnosticoInviabilidadeSerializer(many=True, read_only=True)
    grade = serializers.SerializerMethodField()
    metricas = serializers.SerializerMethodField()

    class Meta:
        model = ExecucaoGeracao
        fields = [
            "id",
            "periodo_letivo",
            "solicitado_por",
            "status",
            "iniciada_em",
            "concluida_em",
            "algoritmo",
            "parametros",
            "violacoes_fracas",
            "aulas_agendadas",
            "diagnosticos",
            "grade",
            "metricas",
        ]

    def get_grade(self, obj: ExecucaoGeracao) -> list[dict]:
        if isinstance(obj.parametros, dict) and isinstance(obj.parametros.get("grade"), list):
            return obj.parametros["grade"]
        return []

    def get_metricas(self, obj: ExecucaoGeracao) -> dict | None:
        if isinstance(obj.parametros, dict) and isinstance(obj.parametros.get("metricas"), dict):
            return obj.parametros["metricas"]
        return None


class SolicitarGeracaoSerializer(serializers.Serializer):
    """Payload de entrada para acionar a geração automática de horários via IDs ou dados do frontend."""

    periodo_letivo_id = serializers.IntegerField(required=False, allow_null=True)
    solicitado_por_id = serializers.IntegerField(required=False, allow_null=True)
    semente = serializers.IntegerField(required=False, allow_null=True, default=None)
    solicitado_por = serializers.DictField(required=False, default=dict)
    accounts = serializers.ListField(child=serializers.DictField(), required=False, default=list)
    slots = serializers.ListField(child=serializers.DictField(), required=False, default=list)
    academic = serializers.ListField(child=serializers.DictField(), required=False, default=list)
    availability = serializers.ListField(child=serializers.DictField(), required=False, default=list)
    allocations = serializers.ListField(child=serializers.DictField(), required=False, default=list)