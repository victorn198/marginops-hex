"""Célula independente dos filtros: localizar somente o cache do snapshot desta análise.
Se o bootstrap usar outro diretório, incluir AQUI sua variável Path já verificada.
Não baixar novamente os Parquets nem criar uma cópia do notebook.
"""
from hashlib import sha256
from pathlib import Path

def localizar_snapshot_marginops(candidatos):
    hashes = {
        "sales.parquet": "fe9d0198e3456d6d35a901e1f32f0f2a199396e26d7bcbe5d93e204f3ca0fbfb",
        "customer.parquet": "658c3c31b62d5c4c81b5c6c90585acb6ea22dc3d917f467c8fe0c9925c96d09a",
        "product.parquet": "a71c03379615b359fa4d57beaa838b93febfc0c4e9328b7e92cf738191dd2a6d",
    }
    for pasta in candidatos:
        arquivos = [Path(pasta)/nome for nome in hashes]
        if not all(arquivo.is_file() for arquivo in arquivos):
            continue
        for arquivo in arquivos:
            with arquivo.open('rb') as origem:
                assinatura = sha256()
                for bloco in iter(lambda: origem.read(1024 * 1024), b''):
                    assinatura.update(bloco)
                if assinatura.hexdigest() != hashes[arquivo.name]:
                    raise ValueError('Snapshot não corresponde ao manifesto eb9985f: '+arquivo.name)
        return tuple(str(arquivo.resolve()) for arquivo in arquivos)
    raise FileNotFoundError('Use o mesmo diretório Parquet validado pela célula de aquisição. Não publique sem o recibo.')

caminho_vendas_conf, caminho_clientes_conf, caminho_produtos_conf = localizar_snapshot_marginops(
    [Path('data/cache'), Path('data/published'), Path('data'), Path('.')])
