"""Nota de aderência de 0 a 10. Mesma vaga e mesmo perfil dão sempre a mesma nota.

Dado que o anúncio não informa vale metade do fator e derruba a confiança: nem
premia nem pune a vaga pelo silêncio, e a pessoa vê que falta confirmar.
"""

from dataclasses import dataclass, field

from atlas_vagas.perfil import Perfil
from atlas_vagas.texto import contem, normalizar, raizes
from atlas_vagas.vaga import SENIORIDADES, Vaga, rotulo

BASTAM = 5  # sem lista de requisitos, 5 habilidades citadas já dão o máximo
TETO_SEM_METADE = 5.0  # nota máxima de quem não atende metade do obrigatório
_FEMININO = {"remoto": "remota", "hibrido": "híbrida"}
_NIVEIS = raizes("junior pleno senior jr pl sr estagio estagiario trainee especialista i ii iii")


@dataclass
class Fator:
    nome: str
    peso: float
    valor: float | None  # 0 a 1; None = o anúncio ou o perfil não informa
    explicacao: str


@dataclass
class Resultado:
    nota: float
    confianca: str  # alta | media | baixa
    decisao: str  # revisar | abaixo do corte | descartar
    fatores: list[Fator]
    motivos_descarte: list[str] = field(default_factory=list)
    lacunas: list[str] = field(default_factory=list)


def avaliar(vaga: Vaga, perfil: Perfil) -> Resultado:
    lacunas: list[str] = []
    fatores = [
        _habilidades(vaga, perfil, lacunas),
        _cargo(vaga, perfil),
        _modalidade(vaga, perfil),
        _senioridade(vaga, perfil),
        _cidade(vaga, perfil),
        _salario(vaga, perfil),
    ]
    total = sum(f.peso for f in fatores)
    soma = sum(f.peso * (0.5 if f.valor is None else f.valor) for f in fatores)
    nota = round(10 * soma / total, 1)
    if _falta_mais_da_metade(vaga, perfil) and nota > TETO_SEM_METADE:
        # Cargo, cidade e modalidade certos não compensam: a triagem elimina antes.
        nota = TETO_SEM_METADE
        fatores[0].explicacao += " Nota limitada a 5,0: falta mais da metade do obrigatório."
    informado = sum(f.peso for f in fatores if f.valor is not None) / total
    confianca = "alta" if informado >= 0.75 else "media" if informado >= 0.5 else "baixa"

    descarte = _descartes(vaga, perfil)
    if descarte:
        decisao = "descartar"
    else:
        decisao = "revisar" if nota >= perfil.corte else "abaixo do corte"
    return Resultado(nota, confianca, decisao, fatores, descarte, lacunas)


def _habilidades(vaga: Vaga, perfil: Perfil, lacunas: list[str]) -> Fator:
    peso = perfil.pesos["habilidades"]
    if not perfil.tenho and not perfil.aprendendo:
        return Fator("habilidades", peso, None, "Seu perfil ainda não tem habilidades.")

    if vaga.requisitos or vaga.desejaveis:
        obrigatorios = [_atende(r, perfil) for r in vaga.requisitos]
        desejaveis = [_atende(r, perfil) for r in vaga.desejaveis]
        lacunas += [
            f"{r} (aprendendo)" if v else r
            for r, v in zip(vaga.requisitos, obrigatorios, strict=True)
            if v < 1
        ]
        partes = [(0.8, obrigatorios), (0.2, desejaveis)]
        usadas = [(p, sum(v) / len(v)) for p, v in partes if v]
        valor = sum(p * media for p, media in usadas) / sum(p for p, _ in usadas)
        grupos = [(obrigatorios, "obrigatórios"), (desejaveis, "desejáveis")]
        texto = f"Atende {' e '.join(f'{_conta(v)} {nome}' for v, nome in grupos if v)}."
        if lacunas:
            texto += f" Falta: {'; '.join(lacunas)}."
        return Fator("habilidades", peso, valor, texto)

    anuncio = f"{vaga.titulo} {vaga.descricao}"
    if not vaga.descricao:
        return Fator("habilidades", peso, None, "Anúncio sem descrição nem requisitos.")
    achadas = [h for h in perfil.tenho if contem(h, anuncio)]
    lacunas += [h for h in perfil.nao_tenho if contem(h, anuncio)]
    precisa = min(BASTAM, max(1, len(perfil.tenho)))
    valor = min(1.0, len(achadas) / precisa)
    texto = (
        f"O anúncio cita o que você sabe: {', '.join(achadas)}."
        if achadas
        else "O anúncio não cita nenhuma habilidade sua."
    )
    return Fator("habilidades", peso, valor, texto)


def _falta_mais_da_metade(vaga: Vaga, perfil: Perfil) -> bool:
    if not vaga.requisitos or not (perfil.tenho or perfil.aprendendo):
        return False
    return sum(_atende(r, perfil) for r in vaga.requisitos) < len(vaga.requisitos) / 2


def _atende(requisito: str, perfil: Perfil) -> float:
    if any(contem(h, requisito) for h in perfil.nao_tenho):
        return 0.0
    if any(contem(h, requisito) for h in perfil.tenho):
        return 1.0
    return 0.5 if any(contem(h, requisito) for h in perfil.aprendendo) else 0.0


def _conta(valores: list[float]) -> str:
    return f"{sum(1 for v in valores if v == 1)} de {len(valores)}"


def _cargo(vaga: Vaga, perfil: Perfil) -> Fator:
    peso = perfil.pesos["cargo"]
    titulo = raizes(vaga.titulo)
    melhor, qual = 0.0, ""
    for cargo in perfil.cargos:
        alvo = raizes(cargo) - _NIVEIS
        if alvo and (parte := len(alvo & titulo) / len(alvo)) > melhor:
            melhor, qual = parte, cargo
    if not perfil.cargos:
        return Fator("cargo", peso, None, "Seu perfil ainda não tem cargos.")
    texto = f"Título parecido com {qual!r}." if qual else "Título diferente dos seus cargos."
    return Fator("cargo", peso, melhor, texto)


def _modalidade(vaga: Vaga, perfil: Perfil) -> Fator:
    peso = perfil.pesos["modalidade"]
    if not vaga.modalidade or not perfil.modalidades:
        return Fator("modalidade", peso, None, "Modalidade não informada.")
    ok = vaga.modalidade in perfil.modalidades
    nome = _FEMININO.get(vaga.modalidade, vaga.modalidade)
    texto = f"Vaga {nome}: você {'' if ok else 'não '}aceita."
    return Fator("modalidade", peso, float(ok), texto)


def _senioridade(vaga: Vaga, perfil: Perfil) -> Fator:
    peso = perfil.pesos["senioridade"]
    if not vaga.senioridade or not perfil.senioridades:
        return Fator("senioridade", peso, None, "Senioridade não informada.")
    nivel = SENIORIDADES.index(vaga.senioridade)
    distancia = min(abs(nivel - SENIORIDADES.index(s)) for s in perfil.senioridades)
    valor = {0: 1.0, 1: 0.4}.get(distancia, 0.0)
    niveis = "1 nível" if distancia == 1 else f"{distancia} níveis"
    texto = f"a {niveis} do seu" if distancia else "no seu nível"
    return Fator("senioridade", peso, valor, f"Vaga {rotulo(vaga.senioridade)}, {texto}.")


def _cidade(vaga: Vaga, perfil: Perfil) -> Fator:
    peso = perfil.pesos["cidade"]
    if vaga.modalidade == "remoto":
        return Fator("cidade", peso, 1.0, "Remota: a cidade não importa.")
    aceitas = [c for c in [perfil.cidade, *perfil.cidades] if c]
    if not vaga.local or not aceitas:
        return Fator("cidade", peso, None, "Cidade não informada.")
    ok = any(contem(c.split(",")[0].split("/")[0], vaga.local) for c in aceitas)
    texto = "está na sua lista" if ok else "fora da sua lista"
    return Fator("cidade", peso, float(ok), f"{vaga.local}: {texto}.")


def _salario(vaga: Vaga, perfil: Perfil) -> Fator:
    peso = perfil.pesos["salario"]
    piso = perfil.piso(vaga.contrato)
    teto = vaga.salario_max or vaga.salario_min
    if not teto or not piso:
        return Fator("salario", peso, None, "Salário não informado.")
    if teto >= piso:
        return Fator("salario", peso, 1.0, "Atende a sua pretensão.")
    falta = (piso - teto) / piso
    valor = max(0.0, 1 - falta / 0.3)
    return Fator("salario", peso, valor, f"{falta:.0%} abaixo da sua pretensão.")


def _descartes(vaga: Vaga, perfil: Perfil) -> list[str]:
    motivos = [f"requisito eliminatório: {r}" for r in vaga.eliminatorios_nao_atendidos]
    motivos += [
        f"palavra bloqueada no título: {p}"
        for p in perfil.palavras_bloqueadas
        if contem(p, vaga.titulo)
    ]
    empresa = normalizar(vaga.empresa)
    motivos += [
        f"empresa bloqueada: {e}" for e in perfil.empresas_bloqueadas if normalizar(e) == empresa
    ]
    if vaga.contrato and perfil.contratos and vaga.contrato not in perfil.contratos:
        motivos.append(f"contrato {rotulo(vaga.contrato)} fora da sua lista")
    if (
        perfil.descartar_fora_da_modalidade
        and vaga.modalidade
        and perfil.modalidades
        and vaga.modalidade not in perfil.modalidades
    ):
        motivos.append(f"modalidade {rotulo(vaga.modalidade)} fora da sua lista")
    teto = vaga.salario_max or vaga.salario_min
    if perfil.descartar_abaixo_do_piso and teto and teto < perfil.piso(vaga.contrato):
        motivos.append("salário abaixo da sua pretensão")
    return motivos
