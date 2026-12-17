# Aurora Saúde — adaptação do Portal Saúde & Bem-Estar

Esta versão utiliza o projeto fornecido como base. O tema visual, os templates e partes da infraestrutura Flask e do JavaScript foram refatorados. Os créditos existentes devem ser mantidos. Use apenas dados e imagens fictícios nas demonstrações escolares. As configurações e as credenciais originais foram preservadas localmente: não publique nem compartilhe os arquivos `.env` e `firebase_credentials.json`.

# Portal Saúde & Bem-Estar

Monolito Flask + Jinja2 com Firebase Firestore, seguindo a atividade prática. Acompanha peso, IMC, % de gordura (Deurenberg), metas e evolução fotográfica. A rota `/math` não existe mais.

## 1. Rodar localmente

```bash
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env              # Windows: copy .env.example .env
python scripts/gerar_chave.py     # cole o resultado em SECRET_KEY no .env
python app.py                     # http://127.0.0.1:5000
```

### Firebase (Firestore)
1. No [console do Firebase](https://console.firebase.google.com), crie um projeto e, em **Firestore Database**, crie o banco.
2. Em **Configurações do projeto → Contas de serviço → Gerar nova chave privada**, salve o arquivo como `firebase_credentials.json` na raiz (ele já está no `.gitignore`). Nunca publique essa chave.
3. Publique `firestore.rules` (bloqueia acesso direto de navegadores; só o servidor, via firebase-admin, lê e grava).
4. Use um projeto de teste vazio para o primeiro cadastro. Se já houver dados, faça backup; não apague coleções. Bancos sem bootstrap precisam de migração administrativa manual antes de cadastrar.

Coleções de nível raiz, ligadas por `user_id`: `usuarios`, `historico_medidas`, `metas`. Auxiliares: `config` (documento `bootstrap`, marca o administrador inicial) e `fotos` (só no modo `firestore`, veja a seção 4).

## 2. Regra do administrador

- **O primeiro usuário cadastrado vira administrador** (o "administrador inicial"). Os demais entram como `user`.
- Só o administrador inicial promove ou rebaixa os outros (botão *Tornar admin / Tornar user* em `/admin/dashboard`) e cria administradores.
- O administrador inicial nunca perde o perfil `admin`, não pode ser desativado e não pode desativar a própria conta.
- Administradores promovidos podem ver o painel, criar usuários comuns e ativar/desativar usuários comuns.
- Perfil e status são relidos do Firestore a cada requisição: rebaixar ou desativar vale na hora.

> Em produção, defina ADMIN_SETUP_TOKEN (valor aleatório privado) e informe-o no primeiro cadastro. O primeiro usuário válido vira administrador; você escolhe a própria senha no formulário. Nenhuma senha padrão é criada ou publicada. Cadastros posteriores não exigem o código.

## 3. Deploy na Vercel

1. Suba o projeto para um repositório no GitHub e importe-o na Vercel (framework: Flask; sem build command).
2. Em **Settings → Environment Variables**, cadastre:

| Variável | Valor |
|---|---|
| `SECRET_KEY` | saída de `python scripts/gerar_chave.py` |
| `ADMIN_SETUP_TOKEN` | outra saída independente de `python scripts/gerar_chave.py` (privada) |
| `STORAGE_BACKEND` | `firestore` (ou `storage` com bucket configurado) |
| `FIREBASE_CREDENTIALS_JSON` | conteúdo inteiro do JSON da conta de serviço (em uma linha). Se der erro de formatação, cole o JSON em **base64** (`base64 -w0 firebase_credentials.json`): o código aceita os dois |

3. Faça o deploy e cadastre sua conta (ela será a administradora). O `vercel.json` usa a detecção Flask atual da Vercel e inclui os templates. `public/static/` contém apenas os assets públicos para CDN; mantenha-os sincronizados com `static/` após alterações (execute `python scripts/sync_assets.py`).

Como a Vercel é *serverless*, o disco não é persistente: por isso, na Vercel, `STORAGE_BACKEND` é `firestore` por padrão (as fotos são reduzidas e guardadas na coleção auxiliar `fotos`). O Firestore pode ter cota gratuita, mas armazenamento, leituras e gravações estão sujeitos às cotas e tarifas vigentes do Firebase/Google Cloud. O caminho em `url_foto` continua `uploads/evolucao/<user_id>/<historico_id>.<ext>` e as imagens são entregues por `/midia/...`, somente para o dono da foto.

Limites a conhecer: a Vercel aceita corpos de requisição de até aproximadamente 4,5 MB; o app limita a requisição a 4 MB para deixar margem ao multipart/form-data. O plano gratuito também tem tempo de execução curto. Se houver falha ao renderizar templates ou carregar CSS/JS após o deploy, confira os logs de build e se `templates/` e `static/` foram enviados no bundle.

## 4. Onde ficam as fotos (`STORAGE_BACKEND`)

| Valor | Quando usar |
|---|---|
| `local` | Desenvolvimento e Render. Grava em `static/uploads/evolucao/<user_id>/<historico_id>.<ext>`. No plano gratuito do Render o disco é efêmero: as fotos somem a cada reinício e as tags `<img>` caem para `default_avatar.png` (`onerror`). |
| `firestore` | Vercel (padrão) ou qualquer lugar em que as fotos precisem persistir sem custo. |
| `storage` | Firebase Storage. **Exige plano Blaze** (pago por uso, com cota gratuita). Defina também `FIREBASE_STORAGE_BUCKET`. |

## 4.1. Deploy no Render
`Procfile`: `web: gunicorn app:app`. Cadastre `SECRET_KEY` e `FIREBASE_CREDENTIALS_JSON` no painel. Para as fotos não sumirem, defina `STORAGE_BACKEND=firestore`.

## 5. Testes
```bash
python -m unittest discover -s tests -t .
```
Os testes usam um Firestore falso em memória (não tocam no seu banco).

## 6. Estrutura
```
config/    settings.py, firebase_config.py
services/  auth_service.py, saude_service.py, tracking_service.py, storage_service.py
routes/    public_routes.py, auth_routes.py, user_routes.py, admin_routes.py (Blueprints)
utils/     decorators.py (@login_required, @admin_required), validacao.py, tempo.py
templates/ base.html, header.html, index, sobre, login, register, dashboard, profile, admin_dashboard, erro
static/    css/, js/ (auth.js, charts.js, admin.js), images/, uploads/evolucao/
app.py  requirements.txt  Procfile  vercel.json  .gitignore  firestore.rules
```

## 7. Decisões e limites
- Cadastro apenas para maiores de 18 anos (a fórmula de Deurenberg e as faixas de gordura são para adultos). Utilize dados fictícios de adultos para demonstrar a atividade escolar.
- Peso ideal = faixa de peso para IMC 18,5–24,9 na sua altura (não é meta prescritiva).
- Cada meta tem um `tipo` (`peso` ou `gordura`) e um `valor_inicial`, campos a mais que o PDF, necessários para desenhar a linha da meta no eixo certo e calcular o % de progresso.
- Todo POST exige token CSRF; logout é POST; `senha_hash` nunca vai para os templates; a sessão guarda só `user_id`, `nome`, `email` e `role`.
- Sem limite de tentativas de login: em produção, considere um proxy/WAF.
- Não testado contra um Firebase real nem em um deploy real da Vercel (ambiente sem rede): valide o fluxo completo depois do primeiro deploy.

## 8. Revisão desta versão
- O PDF mais recente define um monolito Flask/Jinja2, não uma API desacoplada. O CRUD antigo de `database.json` foi adaptado à persistência exclusiva no Firestore.
- Cadastro inicial, seleção de perfil e edição de e-mail são transacionais. A conta inicial permanece protegida. E-mail e senha podem ser editados, exigindo a senha atual na edição pessoal. O ID permanece estável.
- Fotos nunca são servidas diretamente pelo diretório público; a rota autenticada `/midia/` exige titularidade, inclusive para administradores. No modo local o caminho físico exigido no PDF permanece. Use imagens fictícias de teste, sem fotos de colegas.
- O detector de Caps Lock usa o estado fornecido pelos eventos de teclado/ponteiro; o navegador não garante saber o estado físico antes de qualquer evento.
- Verificação desta revisão: compilação Python e sintaxe JavaScript, seis testes de fórmulas existentes aprovados. Testes Flask e de transações adicionados, mas não executados neste ambiente por falta de dependências e de acesso ao Firebase. Execute `pip install -r requirements.txt` e `python -m unittest discover -s tests -t .` antes de publicar. Não houve deploy real.
- Para proteger contas públicas, configure rate limiting no provedor; ainda não há limitação distribuída de tentativas de login implementada.
