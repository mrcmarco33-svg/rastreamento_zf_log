# Controle de Expedições e Rastreio — V4 Supabase

Esta versão substitui o SQLite por **Supabase PostgreSQL** e o login local por **Supabase Auth**.

## Atualização V7 — início da expedição

Execute `migrations/v7_inicio_expedicao.sql` no SQL Editor do Supabase (depois da V6).

- A página **Datas** (antiga "Data de frete") ganhou a aba **Início da expedição**: tabela editável com prévia das alterações.
- Nova permissão especial **Alterar início da expedição**, marcada por usuário em *Administração*. Alterar o número do pedido continua exigindo "Editar vínculos".

## Atualização V6 — data de frete e exclusão

Execute `migrations/v6_frete_e_exclusao.sql` no SQL Editor do Supabase (depois da V5).

- **Data de frete**: ajuste manual da Data Frete por NF ou para todas as NFs de um pedido. A data ajustada vale em todo o app e não é sobrescrita pela importação; apagar o ajuste volta a usar a data da transportadora.
- **Excluir registros**: exclusão de pedidos (com ou sem as NFs) e de NFs (com rastreio e histórico). NFs excluídas podem ir para a lista de **ignoradas**, para não voltarem na próxima importação.
- **Permissões especiais** em *Administração*: Editar vínculos, Alterar data de frete e Excluir registros, marcadas por usuário. Administradores sempre têm todas. As regras também são aplicadas no banco.

## Atualização V5.1 — permissões e melhorias

**Antes de usar, execute `migrations/v5_permissoes_e_correcoes.sql` no SQL Editor do Supabase** (uma vez; pode ser reexecutado sem problemas). Ele:

- cria a permissão **Pode editar vínculos** por usuário (liberada em *Administração*). Administradores sempre podem. Operadores continuam vinculando NFs livres, mas mover/desvincular NFs já vinculadas e corrigir pedidos exige a permissão — a regra vale também no banco;
- cria colunas de data reais (`data_frete_dt`, `prazo_entrega_dt`, `emissao_cte_dt`);
- unifica NFs importadas no formato do Excel (`="37095"`) com a NF correta;
- corrige o fuso horário das ocorrências já gravadas.

Outras novidades: prévia da importação (NFs novas, mudanças de status e aviso de arquivo repetido), filtros por período e UF, gráficos de entregas por dia e NFs por status, alerta de pedidos sem Data Frete, cache de 2 minutos nas consultas e correção da barra superior cobrindo o cabeçalho.

O fuso das datas da transportadora pode ser ajustado em `APP_TIMEZONE` nos Secrets (padrão `America/Manaus`).

## Novidades da interface (V5)

- Visual novo com a identidade **Gree**: logo na barra lateral e no cabeçalho, menu em seções (Consulta, Operação, Conta) e cards de indicadores.
- **Editar vínculos**: tela nova com duas formas de edição:
  - *Por nota fiscal*: tabela editável em que a coluna **Pedido** pode ser trocada (ou marcada como “sem pedido”); as alterações só são gravadas ao clicar em **Salvar alterações**, com prévia do que muda.
  - *Por pedido*: corrigir número e data de início do pedido, mover/remover NFs, adicionar NFs livres e (administrador) excluir o pedido.
- **Vincular NFs** com seleção por caixa de marcação na própria tabela.
- **Kanban** mais leve (cartões em HTML, limite por coluna e busca).
- **Minha senha**: cada usuário troca a própria senha.
- Logos ficam em `assets/` e o tema em `.streamlit/config.toml`.

## O que continua igual

- Cadastro do pedido e data de início da expedição.
- Importação diária do CSV da transportadora.
- Vínculo de uma ou várias NFs a um pedido.
- Um frete com várias NFs pode ser distribuído entre pedidos diferentes.
- Painel, Kanban e histórico.
- Contagem de dias do início da expedição até a `Data Frete`; enquanto ela estiver vazia, conta até hoje.
- Perfis Administrador, Operador e Consulta.
- Auditoria de ações importantes.

## O que mudou

- Banco centralizado no Supabase/PostgreSQL.
- Usuários autenticados pelo Supabase Auth.
- Row Level Security (RLS) no banco.
- Vários usuários podem acessar o mesmo banco pela nuvem.
- Credenciais ficam em `st.secrets`, nunca dentro do código/GitHub.
- Login continua aceitando **usuário + senha**; cada usuário também possui um e-mail interno no Supabase Auth.

---

# 1. Criar o projeto no Supabase

1. Acesse o Supabase e crie um projeto no plano Free.
2. Aguarde o projeto ficar ativo.
3. Abra **SQL Editor**.
4. Crie uma nova query.
5. Copie todo o conteúdo de `supabase_schema.sql`.
6. Execute o script.

O script cria:

- `profiles`
- `orders`
- `invoices`
- `tracking_current`
- `tracking_history`
- `imports`
- `audit_log`
- políticas RLS
- gatilho de criação de perfil

---

# 2. Obter as chaves

No Supabase, obtenha:

- **Project URL**
- **Publishable key** (`sb_publishable_...`)
- **Secret key** (`sb_secret_...`)

A Secret key é equivalente ao antigo `service_role`: ela possui acesso elevado e **nunca deve ser enviada ao GitHub nem exposta ao navegador**.

---

# 3. Configurar localmente

Dentro da pasta do projeto, copie:

```text
.streamlit/secrets.toml.example
```

para:

```text
.streamlit/secrets.toml
```

Preencha:

```toml
SUPABASE_URL = "https://SEU-PROJETO.supabase.co"
SUPABASE_PUBLISHABLE_KEY = "sb_publishable_..."
SUPABASE_SECRET_KEY = "sb_secret_..."
```

`secrets.toml` já está no `.gitignore` e não deve ser commitado.

---

# 4. Criar o primeiro administrador

Depois de executar `supabase_schema.sql`, rode no terminal:

```powershell
.venv\Scripts\activate
pip install -r requirements.txt
python setup_admin.py
```

Informe:

- nome completo;
- nome de usuário;
- e-mail;
- senha.

Esse usuário será criado no Supabase Auth e promovido para `admin` na tabela `profiles`.

Depois disso, novos usuários poderão ser criados diretamente na tela **Usuários** do app.

---

# 5. Migrar o banco atual do SQLite (opcional, recomendado)

Se você quer preservar os pedidos, NFs, rastreios e históricos já existentes na V3, mantenha uma cópia do seu `rastreio.db` e execute:

```powershell
python migrate_sqlite_to_supabase.py "C:\caminho\para\rastreio.db"
```

A migração leva para o Supabase:

- pedidos;
- NFs e vínculos;
- rastreio atual;
- histórico de rastreio;
- importações;
- auditoria antiga.

**Usuários e senhas da V3 não são migrados.** Como as senhas antigas estavam em hash bcrypt, elas não podem ser convertidas para Supabase Auth. Recrie os usuários pela V4.

---

# 6. Testar localmente

```powershell
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

Entre usando o usuário ou e-mail do administrador criado no passo anterior.

---

# 7. Publicar no GitHub

Envie para o repositório:

```text
app.py
requirements.txt
supabase_schema.sql
setup_admin.py
migrate_sqlite_to_supabase.py
README.md
.gitignore
.streamlit/config.toml
.streamlit/secrets.toml.example
```

**Não envie:**

```text
.streamlit/secrets.toml
rastreio.db
.venv/
.env
```

---

# 8. Publicar no Streamlit Community Cloud

1. Entre no Streamlit Community Cloud usando sua conta GitHub.
2. Clique em **Create app**.
3. Selecione o repositório e branch.
4. Main file: `app.py`.
5. Abra **Advanced settings / Secrets**.
6. Cole:

```toml
SUPABASE_URL = "https://SEU-PROJETO.supabase.co"
SUPABASE_PUBLISHABLE_KEY = "sb_publishable_..."
SUPABASE_SECRET_KEY = "sb_secret_..."
```

7. Faça o deploy.

O Streamlit fornecerá um endereço `*.streamlit.app` que pode ser compartilhado com sua equipe.

---

# Segurança

- O Publishable key pode operar apenas dentro do que as políticas RLS permitem.
- O Secret key ignora RLS e fica restrito ao servidor Streamlit via Secrets.
- A senha é gerenciada pelo Supabase Auth e não fica na tabela `profiles`.
- Perfil `viewer`: apenas leitura.
- Perfil `operator`: leitura + operações de expedição/rastreio.
- Perfil `admin`: funções administrativas e usuários.

## Observação sobre o plano gratuito

Projetos gratuitos do Supabase podem ser pausados após um período de baixa atividade. Um projeto pausado pode ser retomado pelo Dashboard. Para um app usado regularmente pela equipe, o próprio uso tende a gerar atividade no banco.
