import sqlite3
import json
import os
import sys
import csv
from collections import Counter

# Adicionar o diretório atual ao path para importar o normalizador
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from backend.utils.keyword_normalizer import KeywordNormalizer

DB_PATH = "academic_data.db"
MAPPING_FILE = "backend/utils/keyword_mapping.json"
AUDIT_LOG_FILE = "scratch/keyword_audit_log.md"
MASTER_RECORD_FILE = "scratch/keyword_master_record.csv"

def run_mapping_generation():
    if not os.path.exists(DB_PATH):
        print(f"Erro: Banco de dados não encontrado em {DB_PATH}")
        return

    print(f"Iniciando Protocolo de Normalização (Etapas A, B, C)...")
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # 1. Coletar todas as palavras-chave brutas
    cursor.execute("SELECT palavras_chave FROM publications WHERE palavras_chave IS NOT NULL AND palavras_chave != ''")
    rows = cursor.fetchall()
    
    # Iniciamos sem mapping prévio para gerar do zero com as novas regras
    normalizer = KeywordNormalizer(mapping_path="") 
    
    raw_counts = Counter()
    for (kw_str,) in rows:
        if kw_str:
            # Separador estrito ; conforme solicitado
            keywords = [k.strip() for k in kw_str.split(';') if k.strip()]
            for k in keywords:
                if len(k) > 1:
                    raw_counts[k] += 1
    
    print(f"Encontradas {len(raw_counts)} formas brutas únicas.")
    
    # 2. Processar cada forma bruta
    groups = {} # key: canonical_order -> list of info
    master_record = [] # Lista para o CSV: [Original, Normalizado, Freq, Categorias, Justificativa]
    
    for kw, freq in raw_counts.items():
        base, logs = normalizer.normalize(kw, return_info=True)
        key = normalizer.get_canonical_order(base)
        
        # Armazena mapeamento temporário para cálculo de frequência
        if key not in groups:
            groups[key] = []
            
        groups[key].append({
            "original": kw,
            "freq": freq,
            "base": base,
            "logs": logs
        })

    # 3. Regra de Conservação (Frequência unitária)
    # Primeiro calculamos a frequência total de cada resultado da singularização
    consolidated_freqs = Counter()
    for key, items in groups.items():
        for item in items:
            consolidated_freqs[item["base"]] += item["freq"]
            
    # Segundo pass: se a singularização não unificou nada (freq total == 1), revertemos
    for key, items in groups.items():
        for item in items:
            # Se houve singularização mas o resultado continua tendo frequência 1
            # E não é uma proteção explícita ou limpeza estrutural
            if consolidated_freqs[item["base"]] == 1:
                has_singularization = any(log["cat"] == "Singularização" for log in item["logs"])
                if has_singularization:
                    # Reverte para a versão básica (Etapa A)
                    original_clean = normalizer.basic_normalize(item["original"])
                    item["base"] = original_clean
                    # Remove logs de singularização para este item
                    item["logs"] = [l for l in item["logs"] if l["cat"] != "Singularização"]

    # 4. Gerar Mapeamento Final e Registro Mestre Consolidado
    final_mapping = {}
    audit_data = [] # Para o MD: foco em singularização e unificação
    master_record = [] # Lista final para o CSV
    
    for key, items in groups.items():
        # Vencedor do grupo por frequência da base singularizada
        base_freqs = Counter()
        for item in items:
            base_freqs[item["base"]] += item["freq"]
        
        winner_base = base_freqs.most_common(1)[0][0]
        
        for item in items:
            # Registrar singularizações/limpezas individuais se houver (já estão nos logs)
            for log in item["logs"]:
                audit_data.append([log["original"], log["mod"], log["cat"], log["just"]])
            
            # Registrar unificação semântica do grupo (Etapa C)
            if item["base"] != winner_base:
                audit_data.append([item["base"], winner_base, "Unificação", f"Ordem Semântica (Grupo: {key})"])
                final_mapping[item["base"]] = winner_base
            
            # Mapear o original (em minúsculo) para o vencedor final
            final_mapping[item["original"].lower()] = winner_base
            
            # Adicionar ao Registro Mestre Final
            cats = ", ".join(set(l["cat"] for l in item["logs"])) if item["logs"] else "Inalterado"
            justs = "; ".join(l["just"] for l in item["logs"]) if item["logs"] else "Manutenção do termo original"
            
            master_record.append({
                "Termo Original": item["original"],
                "Termo Normalizado": winner_base,
                "Frequência": item["freq"],
                "Ajustes Aplicados": cats,
                "Justificativa": justs,
                "Chave Semântica": key
            })

    # 5. Adicionar Correções Manuais Críticas

    # 4. Adicionar Correções Manuais Críticas (Mantenha aqui as correções de ortografia/siglas se necessário)
    manual_fixes = [
        ("gestao", "gestão", "Ortografia", "Acentuação"),
        ("desenvolviemnto", "desenvolvimento", "Ortografia", "Typo"),
        ("desenvolvimento reg.", "desenvolvimento regional", "Padronização", "Abreviatura"),
        ("cidade média", "cidades médias", "Padronização", "Ajuste de plural sugerido"),
        ("pequena cidade", "cidades pequenas", "Padronização", "Ajuste de plural sugerido"),
        ("gestão de recurso hídrico", "gestão de recursos hídricos", "Padronização", "Ajuste de plural sugerido"),
        ("egresso", "egressos", "Padronização", "Ajuste de plural sugerido"),
        ("grupo de interesse", "grupos de interesse", "Padronização", "Ajuste de plural sugerido"),
        ("ator social", "atores sociais", "Padronização", "Ajuste de plural sugerido"),
        ("programa de aquisição de alimento", "programa de aquisição de alimentos", "Padronização", "Ajuste de plural sugerido"),
        ("catador de material reciclável", "catadores de materiais recicláveis", "Padronização", "Ajuste de plural sugerido"),
        ("formação de professor", "formação de professores", "Padronização", "Ajuste de plural sugerido"),
        ("edificação", "edificações", "Padronização", "Ajuste de plural sugerido"),
        ("direito fundamental", "direitos fundamentais", "Padronização", "Ajuste de plural sugerido"),
        ("tecnologia da informação e comunicação", "tecnologias da informação e comunicação", "Padronização", "Ajuste de plural sugerido"),
        ("movimento social urbano", "movimentos sociais urbanos", "Padronização", "Ajuste de plural sugerido"),
        ("cidade sustentável", "cidades sustentáveis", "Padronização", "Ajuste de plural sugerido"),
        ("direito social", "direitos sociais", "Padronização", "Ajuste de plural sugerido"),
        ("nova centralidade", "novas centralidades", "Padronização", "Ajuste de plural sugerido"),
        ("luta de classe", "luta de classes", "Padronização", "Ajuste de plural sugerido"),
        ("uso dos espaço aberto público", "uso do espaço aberto público", "Padronização", "Correção gramatical"),
        ("política de gestão de pessoa", "política de gestão de pessoas", "Padronização", "Ajuste de plural sugerido"),
        ("urbanização de favela", "urbanização de favelas", "Padronização", "Ajuste de plural sugerido"),
        ("modelo dos múltiplo fluxo", "modelo dos múltiplos fluxos", "Padronização", "Ajuste de plural sugerido"),
        ("agricultores familiar", "agricultores familiares", "Padronização", "Ajuste de plural sugerido"),
        ("não - humano", "não - humanos", "Padronização", "Ajuste de plural sugerido"),
        ("feira", "feiras", "Padronização", "Obrigatoriedade de plural"),
        ("consumo de alimento", "consumo de alimentos", "Padronização", "Ajuste de plural sugerido"),
        ("venâncio air", "venâncio aires", "Padronização", "Nome próprio completo"),
        ("compra pública", "compras públicas", "Padronização", "Ajuste de plural sugerido"),
        ("política social", "políticas sociais", "Padronização", "Ajuste de plural sugerido"),
        ("políticas social", "políticas sociais", "Padronização", "Ajuste de plural sugerido"),
        ("direitos humano", "direitos humanos", "Padronização", "Ajuste de plural sugerido"),
        ("direito humano", "direitos humanos", "Padronização", "Ajuste de plural sugerido"),
        ("biogá", "biogás", "Ortografia", "Termo correto"),
        ("sete queda", "sete quedas", "Nome Próprio", "Nome geográfico completo"),
        ("lel", "leis", "Ortografia", "Termo correto"),
        ("campos dos goytacaze", "campos dos goytacazes", "Nome Próprio", "Nome geográfico completo"),
        ("campos dos goytacaze (rj)", "campos dos goytacazes (rj)", "Nome Próprio", "Nome geográfico completo"),
        ("cidade - porto alegre (rs)", "cidades - porto alegre (rs)", "Padronização", "Ajuste de plural sugerido"),
        ("planejamento urbano - cidade", "planejamento urbano - cidades", "Padronização", "Ajuste de plural sugerido"),
        ("diretrize", "diretrizes", "Ortografia", "Termo correto"),
        ("ator político - territorial", "atores político - territoriais", "Padronização", "Ajuste de plural sugerido"),
        ("cidade - rio grande do sul", "cidades - rio grande do sul", "Padronização", "Ajuste de plural sugerido"),
        ("modelo espacial - centralidade urbana", "modelos espaciais - centralidade urbana", "Padronização", "Ajuste de plural sugerido"),
        ("mina geral", "minas gerais", "Nome Próprio", "Nome geográfico completo"),
        ("bueno air", "buenos aires", "Nome Próprio", "Nome geográfico completo"),
        ("buenos aire", "buenos aires", "Nome Próprio", "Nome geográfico completo"),
        ("agua potavel", "água potável", "Ortografia", "Termo correto"),
        ("abastecimento - agua potavel - bueno air", "abastecimento - água potável - buenos aires", "Padronização", "Ajuste completo"),
        ("abastecimento - agua potavel - buenos aires", "abastecimento - água potável - buenos aires", "Padronização", "Ajuste completo"),
        ("politica urbana - bueno air", "política urbana - buenos aires", "Padronização", "Ajuste completo"),
        ("politica urbana - buenos aires", "política urbana - buenos aires", "Padronização", "Ajuste completo"),
        ("angra dos rei (rj)", "angra dos reis (rj)", "Nome Próprio", "Nome geográfico completo"),
        ("política pública", "políticas públicas", "Padronização", "Ajuste de plural sugerido"),
        ("políticas pública", "políticas públicas", "Padronização", "Ajuste de plural sugerido"),
        ("política pública de saúde", "políticas públicas de saúde", "Padronização", "Ajuste de plural sugerido"),
        ("políticas pública de saúde", "políticas públicas de saúde", "Padronização", "Ajuste de plural sugerido"),
        ("política pública de educação", "políticas públicas de educação", "Padronização", "Ajuste de plural sugerido"),
        ("políticas pública de educação", "políticas públicas de educação", "Padronização", "Ajuste de plural sugerido"),
        ("política pública de habitação", "políticas públicas de habitação", "Padronização", "Ajuste de plural sugerido"),
        ("políticas pública de habitação", "políticas públicas de habitação", "Padronização", "Ajuste de plural sugerido"),
        ("política pública educacional", "políticas públicas educacionais", "Padronização", "Ajuste de plural sugerido"),
        ("políticas pública educacional", "políticas públicas educacionais", "Padronização", "Ajuste de plural sugerido"),
        ("política pública urbana", "políticas públicas urbanas", "Padronização", "Ajuste de plural sugerido"),
        ("políticas pública urbana", "políticas públicas urbanas", "Padronização", "Ajuste de plural sugerido"),
        ("política pública social", "políticas públicas sociais", "Padronização", "Ajuste de plural sugerido"),
        ("políticas pública social", "políticas públicas sociais", "Padronização", "Ajuste de plural sugerido"),
        ("política pública cultural", "políticas públicas culturais", "Padronização", "Ajuste de plural sugerido"),
        ("políticas pública cultural", "políticas públicas culturais", "Padronização", "Ajuste de plural sugerido"),
        ("política pública ambiental", "políticas públicas ambientais", "Padronização", "Ajuste de plural sugerido"),
        ("políticas pública ambiental", "políticas públicas ambientais", "Padronização", "Ajuste de plural sugerido"),
        ("avaliação de política pública", "avaliação de políticas públicas", "Padronização", "Ajuste de plural sugerido"),
        ("avaliação de políticas pública", "avaliação de políticas públicas", "Padronização", "Ajuste de plural sugerido"),
        ("análise de política pública", "análise de políticas públicas", "Padronização", "Ajuste de plural sugerido"),
        ("análise de políticas pública", "análise de políticas públicas", "Padronização", "Ajuste de plural sugerido"),
    ]
    # 5. Adicionar Correções Manuais Críticas e Atualizar Registro Mestre
    mapping_dict = {orig: dest for orig, dest, cat, just in manual_fixes}
    
    # Aplicar correções manuais ao mapeamento JSON (incluindo redirecionamento de grupos)
    for orig, dest, cat, just in manual_fixes:
        final_mapping[orig] = dest
        # Se algum termo do grupo apontava para 'orig', agora deve apontar para 'dest'
        for k in list(final_mapping.keys()):
            if final_mapping[k] == orig:
                final_mapping[k] = dest
    
    # Aplicar correções manuais retroativamente ao Registro Mestre
    for row in master_record:
        curr_norm = row["Termo Normalizado"].lower()
        if curr_norm in mapping_dict:
            row["Termo Normalizado"] = mapping_dict[curr_norm]
            
            # Limpeza de logs automáticos quando há sobreposição manual
            # 1. Ajustes Aplicados: Remove "Singularização"
            cats = [c.strip() for c in row["Ajustes Aplicados"].split(",") if c.strip()]
            if "Singularização" in cats:
                cats.remove("Singularização")
            if "Padronização" not in cats:
                cats.append("Padronização")
            row["Ajustes Aplicados"] = ", ".join(cats)
            
            # 2. Justificativa: Remove "Flexão de número" e prioriza o mapeamento manual
            justs = [j.strip() for j in row["Justificativa"].split(";") if j.strip()]
            justs = [j for j in justs if "Flexão de número" not in j and j != "Manutenção do termo original"]
            
            manual_note = "Mapeamento manual superior"
            if manual_note not in justs:
                justs.append(manual_note)
            row["Justificativa"] = "; ".join(justs)

    # 5. Salvar Arquivo de Mapeamento (JSON)
    os.makedirs(os.path.dirname(MAPPING_FILE), exist_ok=True)
    with open(MAPPING_FILE, 'w', encoding='utf-8') as f:
        json.dump(final_mapping, f, ensure_ascii=False, indent=2)

    # 6. Salvar Registro Mestre (CSV Real Table)
    with open(MASTER_RECORD_FILE, 'w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=master_record[0].keys(), delimiter=',', quotechar='"')
        writer.writeheader()
        writer.writerows(master_record)

    # 7. Salvar Relatório de Auditoria (Markdown)
    seen_audit = set()
    unique_audit = []
    for row in audit_data:
        row_tuple = tuple(row)
        if row_tuple not in seen_audit:
            unique_audit.append(row)
            seen_audit.add(row_tuple)
    unique_audit.sort(key=lambda x: (x[2], x[0]))

    md_log = [
        "# 📋 Registro de Normalização de Palavras-Chave",
        "\n> **Status:** Concluído. Este log foca em ajustes estruturais e gramaticais.",
        "\n## 📊 Resumo",
        f"- **Keywords Brutas Analisadas (DB):** {len(raw_counts)}",
        f"- **Ajustes de Singularização/Unificação:** {len(unique_audit)}",
        f"- **Registro Completo:** [Ver CSV Mestre]({os.path.basename(MASTER_RECORD_FILE)})",
        "\n## 📝 Amostra de Ajustes",
        "\n| Original | ➡️ | Normalizado | Categoria | Justificativa |",
        "| :--- | :---: | :--- | :--- | :--- |"
    ]
    # Mostrar os primeiros 500 para não estourar o MD, o resto está no CSV
    for row in unique_audit[:500]:
        md_log.append(f"| `{row[0]}` | ➡️ | `{row[1]}` | **{row[2]}** | {row[3]} |")
    
    if len(unique_audit) > 500:
        md_log.append(f"\n*... e outros {len(unique_audit) - 500} ajustes detalhados no arquivo CSV.*")

    with open(AUDIT_LOG_FILE, 'w', encoding='utf-8') as f:
        f.write("\n".join(md_log))
        
    print(f"Processo concluído:")
    print(f"- Mapping: {MAPPING_FILE}")
    print(f"- CSV Mestre: {MASTER_RECORD_FILE}")
    print(f"- Log MD: {AUDIT_LOG_FILE}")
    conn.close()

if __name__ == "__main__":
    run_mapping_generation()
