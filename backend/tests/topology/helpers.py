"""Helpers compartilhados dos testes da topologia persistida (seed em memória)."""
import json

import numpy as np

from backend.database.models import PPG, Publication, PublicationEmbedding, University


def seed_db(db, n=6):
    uni = University(name="FURB", acronym="FURB", region="SUL")
    db.add(uni)
    db.commit()
    ppg = PPG(nome_programa="PG", sigla="PG", nota_capes="5", university_id=uni.id)
    db.add(ppg)
    db.commit()
    pubs = []
    rng = np.random.default_rng(42)
    for i in range(n):
        pub = Publication(
            titulo=f"Pub Cache {i}",
            autor=f"Autor {i}",
            fonte_url=f"http://test.com/cache/{i}",
            ppg_id=ppg.id,
            ano=2021,
            tipo_documento="Tese",
        )
        db.add(pub)
        db.flush()
        vec = (rng.random(8) + (0.5 if i % 2 == 0 else -0.2)).tolist()
        db.add(
            PublicationEmbedding(
                publication_id=pub.id,
                texto_concatenado="texto",
                embeddings_ia=json.dumps(vec),
                vetorizacao_tf_idf=json.dumps(vec),
            )
        )
        pubs.append(pub)
    db.commit()
    return pubs
