# Encurtador de URLs

Backend em FastAPI para encurtamento de URLs e análise de acessos.
Já implementa criação de links, redirecionamento HTTP 302, gravação de acessos,
estatísticas e desativação. PostgreSQL é o banco da aplicação e dos testes de
integração. SQLAlchemy acessa os dados e Alembic versiona o esquema.

A aplicação não possui contas, login ou isolamento por proprietário. As rotas de
gestão são abertas para desenvolvimento local, e o Compose publica as portas
apenas em `127.0.0.1`.

## Implantação no AWS Academy Learner Lab

O Terraform em [terraform/](terraform/) cria uma VPC, uma sub-rede pública e uma
EC2 Amazon Linux 2023. O Terraform empacota o código local e envia o pacote para
um bucket S3 privado. A instância baixa o pacote, instala Docker Compose e
executa o PostgreSQL, as migrações e a API. O Nginx publica a
interface e a API na porta 80. O banco fica acessível apenas na própria instância.
O padrão é `t3.small` em `us-east-1`. Confirme os tipos de instância e as regiões
habilitados no seu laboratório. A EC2 usa o perfil IAM existente
`LabInstanceProfile` para baixar o pacote. Se o laboratório oferecer um perfil
compatível com outro nome, ajuste `instance_profile`.

1. Inicie o Learner Lab. Em **AWS Details → AWS CLI**, copie as credenciais
   temporárias para `%USERPROFILE%\.aws\credentials` no Windows ou
   `~/.aws/credentials` em Linux e macOS. No arquivo, use a seção
   `[academy]` e mantenha os três campos `aws_access_key_id`,
   `aws_secret_access_key` e `aws_session_token`.
2. Na raiz do projeto, execute os comandos abaixo no PowerShell. Edite
   `terraform/terraform.tfvars` antes de prosseguir. Em `http_cidrs` informe
   o IPv4 público autorizado seguido de `/32`, ou os CIDRs da turma.

```powershell
$env:AWS_PROFILE = "academy"
Copy-Item terraform/terraform.tfvars.example terraform/terraform.tfvars
```

3. Inicialize e revise o plano antes de aplicar. Se o AWS CLI estiver instalado,
   `aws sts get-caller-identity` permite conferir a identidade usada.

```powershell
terraform -chdir=terraform init
terraform -chdir=terraform validate
terraform -chdir=terraform plan -out=academy.tfplan
terraform -chdir=terraform apply academy.tfplan
```

4. O primeiro boot pode levar alguns minutos. A partir de um IP autorizado,
   verifique a prontidão e rode o smoke test existente.

```powershell
$url = terraform -chdir=terraform output -raw app_url
Invoke-RestMethod "$url/health/ready"
python scripts/smoke_test.py --base-url $url
```

Se a aplicação não subir, use o ID do output `instance_id` para consultar
**Get system log** no console EC2. Se tiver configurado `ssh_key_name` e
`ssh_cidr`, conecte como `ec2-user` e consulte
`sudo tail -n 100 /var/log/cloud-init-output.log` e
`sudo journalctl -u encurtador -b`.

O estado do Terraform fica na máquina que executou o deploy. Guarde-o para
gerenciar os mesmos recursos e renove as credenciais ao expirar a sessão.
O IP público pode mudar após parar e iniciar a EC2. Nesse caso, execute
`terraform -chdir=terraform apply -refresh-only` e consulte novamente
`app_url`. A API atualiza a URL base na inicialização, mas links já
distribuídos com o IP antigo deixam de funcionar.

O PostgreSQL persiste no disco da instância entre reinícios. Antes de mudar
o código ou qualquer parâmetro que resulte na substituição da EC2, faça
backup se precisar dos dados. Ao terminar o laboratório, execute
`terraform -chdir=terraform destroy` com as credenciais válidas. A destruição
remove o disco da instância e os dados do banco.

## Execução recomendada com Docker Compose

Requisitos: Docker com Compose v2. Python 3.12 ou superior é necessário apenas
para executar testes, smoke test ou o servidor fora do contêiner.

1. Abra um terminal na pasta raiz do projeto, `encurtador-urls`.
2. Crie `.env` com base em `.env.example`.

PowerShell no Windows:

```powershell
Copy-Item .env.example .env
docker compose up --build -d
docker compose ps -a
```

Linux ou macOS:

```bash
cp .env.example .env
docker compose up --build -d
docker compose ps -a
```

O banco deve ficar saudável, o serviço `migrate` deve terminar com código 0 e a
API deve ficar saudável. As migrações são executadas antes de iniciar a API.
Somente `api` declara `build`; `migrate` reutiliza a mesma imagem local. Isso
evita duas construções concorrentes publicando a mesma tag. Para construir e
iniciar em etapas separadas, use `docker compose build api` e depois
`docker compose up -d --no-build`.

- Swagger para testar as rotas: <http://localhost:8000/docs>
- Contrato OpenAPI: <http://localhost:8000/openapi.json>
- Vivacidade: <http://localhost:8000/health/live>
- Prontidão com banco e tabelas: <http://localhost:8000/health/ready>

Para ver erros de inicialização:

```bash
docker compose logs api migrate db
```

O exemplo usa uma senha demonstrativa local. Ao alterá-la, mantenha `DATABASE_URL`
coerente para a execução nativa; dentro do Compose, a conexão é construída a
partir de `POSTGRES_USER`, `POSTGRES_PASSWORD` e `POSTGRES_DB`. Alterar `.env` não
troca a senha de um banco já inicializado em um volume.

## Primeiro teste pelo Swagger

1. Abra `POST /api/v1/links`, clique em **Try it out** e envie:

```json
{"original_url": "https://example.com/material?turma=1#inicio"}
```

2. Copie `short_url` da resposta e abra em outra aba do navegador.
3. Consulte `GET /api/v1/links/{code}` para conferir `total_accesses`.
4. Consulte `GET /api/v1/links/{code}/stats` para os dados do gráfico.
5. Execute `POST /api/v1/links/{code}/deactivate`. Um novo acesso deve retornar 410.

O redirecionamento deve ser testado abrindo o link ou com um cliente que não
siga redirects. A interface Swagger pode seguir o destino e apresentar um erro
de CORS ao tentar ler o site externo, mesmo que o backend tenha respondido 302.
Não é preciso habilitar CORS no backend para corrigir esse comportamento.

Também é possível executar, em outro terminal:

```bash
python scripts/smoke_test.py
```

Esse script verifica o fluxo completo, cria um link de demonstração e o deixa
desativado no fim. Nenhuma requisição é enviada ao destino externo pelo script.

## Rotas

| Método | Caminho | Finalidade |
| --- | --- | --- |
| POST | `/api/v1/links` | Criar link; corpo com `original_url` |
| GET | `/api/v1/links` | Listar com `limit`, `offset` e filtro opcional `active` |
| GET | `/api/v1/links/{code}` | Consultar link e total de acessos de todo o histórico |
| POST | `/api/v1/links/{code}/deactivate` | Desativar sem apagar eventos; operação idempotente |
| GET | `/api/v1/links/{code}/stats` | Estatísticas por período, dia e navegador |
| GET | `/r/{code}` | Registrar acesso e redirecionar |
| GET | `/health/live` | Confirmar processo ativo |
| GET | `/health/ready` | Confirmar conectividade e tabelas |

Exemplo de período:

```text
/api/v1/links/SEUCODIGO/stats?start_date=2026-11-01&end_date=2026-11-21
```

O período inclui as duas datas e aceita até 366 dias. As datas suportadas vão
de 1970-01-01 a 9998-12-31. Por padrão, são os últimos 30 dias, incluindo hoje.
Ao informar apenas `end_date`, o intervalo termina nessa data. O total dessa
rota considera **o período selecionado**; o total em consulta/listagem considera
**todo o histórico**. Dias sem acessos aparecem com zero.

## Regras e decisões

- Códigos aleatórios de oito caracteres com letras e números, sensíveis a maiúsculas.
  Uma restrição UNIQUE protege a unicidade. Colisões são repetidas no máximo cinco vezes.
- Somente destinos HTTP/HTTPS; URLs com credenciais, caracteres de controle ou
  mais de 4096 caracteres são recusadas. Destinos são normalizados pela validação.
- O backend não baixa nem inspeciona o conteúdo das URLs cadastradas.
- URLs curtas usam `BASE_URL`, sem confiar no cabeçalho Host enviado pelo cliente.
- O evento é confirmado no banco antes do HTTP 302. Se a gravação falhar, retorna
  503 e não redireciona. Não há fila em memória que possa perder eventos após a resposta.
- Eventos são gravados individualmente; não há contador compartilhado sujeito a
  perda de incrementos. Locks de linha serializam acessos com a desativação.
- Um código inexistente retorna 404; um link desativado retorna 410.
- Respostas enviam `Cache-Control: no-store` para preservar a medição dos acessos.
- Os eventos usam timestamp com fuso. A consulta diária usa America/Fortaleza.
- O navegador é estimado pelo User-Agent; IP e User-Agent completo não são persistidos.
  Robôs e prévias podem contar como acessos. Não há identificação de pessoas únicas.
- Logs JSON registram status, duração, ID da requisição e rota normalizada, sem
  gravar destino completo, query string, senha ou corpo das requisições.

## Execução nativa com banco no Docker

Crie `.env` e suba somente o banco:

```bash
docker compose up -d db
python -m venv .venv
```

Ative o ambiente no Linux/macOS com `source .venv/bin/activate`. No PowerShell,
use `.\.venv\Scripts\Activate.ps1`.
Se preferir não ativar, invoque diretamente `.venv/Scripts/python.exe` no Windows.

```bash
python -m pip install -r requirements-dev.txt
python -m alembic upgrade head
python -m uvicorn app.main:create_app --factory --reload --host 127.0.0.1 --port 8000 --no-access-log
```

Use a raiz do projeto como diretório de trabalho. `app.main` expõe uma factory;
não é necessário criar tabelas automaticamente no startup. Para senhas com
caracteres especiais em `DATABASE_URL`, use codificação URL na senha.

## Testes e verificação do código

Dependências de teste ficam em `requirements-dev.txt`, com versões fixadas.

Testes unitários, sem servidor de banco:

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q tests/unit
python -m ruff check .
python -m ruff format --check .
```

Os testes de integração usam **um banco PostgreSQL separado e descartável**.
As tabelas são limpas entre casos. Não aponte testes para um banco com dados úteis.
O runner exige que o nome do banco termine em `_test`.

```bash
docker compose -p encurtador-tests -f compose.test.yaml up -d --wait
```

Copie `.env.test.example` para `.env.test` (`Copy-Item` no PowerShell ou `cp` no
Linux/macOS). Depois:

```bash
python -m pytest -q --cov=app --cov-report=term-missing
docker compose -p encurtador-tests -f compose.test.yaml down
```

As migrações serão aplicadas pelo fixture de integração. A suíte cobre criação,
validação, colisões, redirecionamento, erro de commit, desativação, estatísticas,
fronteira de dia, concorrência, persistência após recriar a aplicação e logs.
Os testes unitários usam mocks nas operações do banco; não substituem a integração.

## Organização do código

| Caminho | Responsabilidade |
| --- | --- |
| `app/main.py` | Factory, registro de rotas, logs e tratamento de erros |
| `app/config.py` | Configuração por ambiente e `.env` |
| `app/database.py` | Engine, base dos modelos e sessão por requisição |
| `app/models.py` | Tabelas de links e eventos |
| `app/schemas.py` | Contratos de entrada e saída e validação |
| `app/services.py` | Regras de criação, acessos e estatísticas |
| `app/routes.py` | Endpoints HTTP |
| `migrations/` | Evolução do esquema com Alembic |
| `tests/unit/` | Verificações sem PostgreSQL |
| `tests/integration/` | API e persistência com PostgreSQL real |
| `scripts/smoke_test.py` | Verificação funcional do servidor iniciado |

## Persistência e encerramento

```bash
docker compose restart api
docker compose down
```

Os comandos acima preservam o volume do banco. Para apagar os dados locais
deliberadamente, use `docker compose down -v`. Não é necessário apagar o volume
para aplicar novas migrações. Ao criar uma nova migração, revise o código gerado
antes de executar `alembic upgrade head`.

Referências técnicas:
[FastAPI](https://fastapi.tiangolo.com/tutorial/sql-databases/),
[SQLAlchemy](https://docs.sqlalchemy.org/en/20/orm/session_transaction.html),
[Alembic](https://alembic.sqlalchemy.org/en/latest/tutorial.html) e
[Docker Compose](https://docs.docker.com/compose/how-tos/startup-order/).
