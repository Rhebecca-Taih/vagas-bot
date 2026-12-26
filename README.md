<img src="./assets/readme/cabecalho.svg" width="100%" alt="Bot de Vagas TI: uma busca a cada 30 minutos, só o que combina com o perfil, o aviso chega no Telegram"/>

<br>

<div align="center">
  <samp>
    Monitoramento de vagas de estágio e de início de carreira em TI,<br>
    com filtro por perfil, nota de 1 a 5 estrelas e aviso no Telegram.
  </samp>
  <br><br>
  <img src="https://img.shields.io/badge/Python-000000?style=for-the-badge&logo=python&logoColor=deaaf9" alt="Python"/>
  <img src="https://img.shields.io/badge/GitHub_Actions-000000?style=for-the-badge&logo=githubactions&logoColor=deaaf9" alt="GitHub Actions"/>
  <img src="https://img.shields.io/badge/Telegram_Bot_API-000000?style=for-the-badge&logo=telegram&logoColor=deaaf9" alt="Telegram Bot API"/>
  <img src="https://img.shields.io/badge/status-finalizado-8323B5?style=for-the-badge&labelColor=000000" alt="Status: finalizado"/>
</div>

<br>

<div align="center">
  <img src="./assets/readme/demonstracao.webp" width="100%" alt="Animação das mensagens do bot: três vagas novas agrupadas por estrelas, um aviso com prazo que encerra amanhã e o resumo do dia"/>
  <br>
  <sub>Mensagens no formato real do bot, com vagas fictícias</sub>
</div>

<br>

<h2 align="center"><samp>⋆˚✮ Contexto</samp></h2>

<br>

<img align="left" width="36" src="./assets/readme/icone-info-4.svg" alt=""/> Vagas de estágio em TI ficam distribuídas em vários portais, cada um com a sua própria busca, e muitas encerram as inscrições em poucos dias. O Bot de Vagas TI consulta essas fontes a cada 30 minutos, em sessões diárias, aplica os critérios de área, nível, local e modalidade, e envia pelo Telegram apenas as vagas novas, já ordenadas por relevância e prazo de inscrição.

<br>

<h2 align="center"><samp>⋆˚✮ Funcionalidades</samp></h2>

<div align="center">
  <img src="./assets/readme/cartao-coleta.svg" width="412" alt="Coleta: CIEE, Gupy, LinkedIn e Eureca; Greenhouse e Workday; Programas de estágio escolhidos; Busca a cada 30 minutos"/>
  <img src="./assets/readme/cartao-filtro-por-perfil.svg" width="412" alt="Filtro por perfil: Área e nível de entrada; Local e modalidade; Apenas inscrições abertas; Anúncios duplicados unificados"/>
  <img src="./assets/readme/cartao-classificacao.svg" width="412" alt="Classificação: Nota de 1 a 5 estrelas; Aderência ao perfil; Empresas prioritárias; Ordem por nota e prazo"/>
  <img src="./assets/readme/cartao-avisos-no-telegram.svg" width="412" alt="Avisos no Telegram: Um bot por tipo de vaga; Cada vaga avisada uma vez; Resumo diário às 18h05; Lembrete de prazo perto do fim"/>
</div>

<br>

<h2 align="center"><samp>⋆˚✮ Destaques técnicos</samp></h2>

<div align="center">
  <img src="./assets/readme/caminho.svg" width="100%" alt="Caminho das vagas: o bot consulta as fontes públicas a cada 30 minutos, recebe as vagas abertas e envia só as novas ao Telegram"/>
</div>

<img align="left" width="36" src="./assets/readme/icone-nuvem.svg" alt=""/> **Coleta por APIs públicas:** as fontes são consultadas pelas mesmas APIs JSON que os próprios portais utilizam, em vez de automação de navegador, o que torna cada execução leve e rápida.

<img align="left" width="36" src="./assets/readme/icone-agenda.svg" alt=""/> **Prazo conferido no cronograma:** a data de fim da inscrição vem do cronograma de cada processo seletivo, além do status informado pela fonte.

<img align="left" width="36" src="./assets/readme/icone-filtro.svg" alt=""/> **Filtro com pesos distintos:** termos amplos contam apenas no título; na descrição, a vaga precisa citar vários termos técnicos diferentes. A comparação é feita por palavra, e termos curtos exigem a palavra inteira.

<img align="left" width="36" src="./assets/readme/icone-lupa.svg" alt=""/> **Anúncio lido por completo:** no LinkedIn, a modalidade e a situação da vaga vêm do texto do anúncio, não do filtro de busca.

<img align="left" width="36" src="./assets/readme/icone-atualizar.svg" alt=""/> **Sessão contínua:** cada disparo do GitHub Actions abre uma sessão de até 5h30, com uma busca a cada 30 minutos. O GitHub atrasa os disparos, e a primeira sessão costuma abrir no início da tarde.

<img align="left" width="36" src="./assets/readme/icone-relogio.svg" alt=""/> **Frequência controlada por fonte:** pausa entre requisições em todas as fontes e intervalo mínimo de 3 horas entre buscas no LinkedIn, com retomada do ponto em que a busca parou.

<img align="left" width="36" src="./assets/readme/icone-balao.svg" alt=""/> **Envio resiliente:** retentativa com espera progressiva, respeito ao limite de taxa do Telegram e divisão automática de mensagens longas.

<img align="left" width="36" src="./assets/readme/icone-trava.svg" alt=""/> **Dados fora do repositório:** as vagas já avisadas ficam no cache do GitHub Actions, tokens e critérios pessoais ficam nos Secrets, e os logs públicos registram apenas contagens.

<br>

<h2 align="center"><samp>⋆˚✮ Aprofundamento do Projeto</samp></h2>

<h3 align="center"><samp>✮ Como funciona</samp></h3>

<div align="center">
  <img src="./assets/readme/etapa-a-cada-30-minutos.svg" width="412" alt="1. A cada 30 minutos: Restaura o histórico de vagas avisadas; Coleta as vagas abertas em cada fonte; Confere o prazo no cronograma da seleção; Lê o anúncio completo no LinkedIn"/>
  <img src="./assets/readme/etapa-ao-aplicar-os-criterios.svg" width="412" alt="2. Ao aplicar os critérios: Descarta área e empresa fora do perfil; Aceita remota que não exige outra cidade; Aceita híbrida apenas na cidade base; Limita presencial à empresa prioritária"/>
  <img src="./assets/readme/etapa-ao-encontrar-vagas-novas.svg" width="412" alt="3. Ao encontrar vagas novas: Atribui de 1 a 5 estrelas; Ordena por estrelas e prazo; Envia ao bot do tipo de cada vaga; Salva o histórico atualizado"/>
  <img src="./assets/readme/etapa-as-18h05.svg" width="412" alt="4. Às 18h05: Executa a última busca do dia; Agrupa as vagas do dia por estrelas; Lembra as que encerram em até 3 dias; Envia o resumo a cada bot"/>
</div>

<h3 align="center"><samp>✮ Pré-Requisitos</samp></h3>

<div align="center">
  <a href="https://github.com"><img src="./assets/readme/ferramenta-conta-no-github.svg" width="412" alt="Conta no GitHub: execução agendada pelo Actions"/></a>
  <a href="https://t.me/BotFather"><img src="./assets/readme/ferramenta-bot-do-telegram.svg" width="412" alt="Bot do Telegram: criado pelo @BotFather"/></a>
  <a href="https://www.python.org"><img src="./assets/readme/ferramenta-python-3-10.svg" width="412" alt="Python 3.10+: apenas para a execução local"/></a>
  <a href="https://git-scm.com"><img src="./assets/readme/ferramenta-git.svg" width="412" alt="Git: apenas para a execução local"/></a>
</div>

<h3 align="center"><samp>✮ Configuração</samp></h3>

<img align="left" width="36" src="./assets/readme/icone-atualizar.svg" alt=""/> A busca e o resumo rodam no GitHub Actions, sem depender de uma máquina ligada:<br><br>

<img align="left" width="36" src="./assets/readme/icone-1.svg" alt=""/> Faça um fork deste repositório.<br><br>

<img align="left" width="36" src="./assets/readme/icone-2.svg" alt=""/> Cadastre as variáveis abaixo em **Settings → Secrets and variables → Actions**. Os nomes, prontos para copiar, estão em [`env.exemplo`](./configuracao/env.exemplo).

<img align="left" width="36" src="./assets/readme/icone-3.svg" alt=""/> Na aba **Actions**, habilite os workflows e execute o workflow manualmente com a opção `marcar_atuais_como_vistas`, que registra as vagas já abertas sem enviá-las.

<img align="left" width="36" src="./assets/readme/icone-4.svg" alt=""/> A partir daí, a busca segue os horários do último cartão.<br><br>

<div align="center">
  <img src="./assets/readme/ajuste-bots-do-telegram.svg" width="412" alt="Bots do Telegram. TELEGRAM_ESTAGIO_BOT_TOKEN / _CHAT_ID: vagas de estágio (obrigatório); TELEGRAM_PRIORIDADE_BOT_TOKEN / _CHAT_ID: empresa prioritária (opcional); TELEGRAM_TI_BOT_TOKEN / _CHAT_ID: vagas que não são estágio (opcional)"/>
  <img src="./assets/readme/ajuste-area-e-local.svg" width="412" alt="Área e local. CIDADE_BASE / UF_BASE: cidade das híbridas e estado das remotas; AREA_TERMOS / AREA_TERMOS_TITULO: termos da área desejada; AREA_EXCLUIR / AREA_EXCLUIR_TITULO: termos que descartam a vaga"/>
  <img src="./assets/readme/ajuste-estrelas-e-empresas.svg" width="412" alt="Estrelas e empresas. ESTRELAS_TERMOS_AREA / _PERFIL: termos do título que somam estrelas; EMPRESAS_PRIORITARIAS: sempre exibidas; EMPRESAS_BLOQUEADAS: nunca exibidas; GRUPOS_VAGAS_EXCLUSIVAS: públicos cujas vagas são descartadas"/>
  <img src="./assets/readme/ajuste-fontes.svg" width="412" alt="Fontes. GREENHOUSE_EMPRESAS: quadros de vagas do Greenhouse; WORKDAY_EMPRESAS: empresa|servidor|site|nome; PROGRAMAS_MONITORADOS: nome|página, separados por vírgula"/>
  <img src="./assets/readme/ajuste-site-da-empresa-prioritaria.svg" width="412" alt="Site da empresa prioritária. PRIORIDADE_NOME_EMPRESA: nome exibido nas vagas; PRIORIDADE_FIRESTORE_PROJETO / _CHAVE: acesso público ao site de carreiras; PRIORIDADE_URL_VAGAS: página de vagas"/>
  <img src="./assets/readme/ajuste-horarios-de-brasilia.svg" width="412" alt="Horários de Brasília. 7h às 17h, de hora em hora: abre uma sessão, se nenhuma estiver aberta; 7h às 17h30, a cada 30 minutos: busca vagas novas; 18h05: faz a última busca e envia o resumo"/>
</div>

<img align="left" width="36" src="./assets/readme/icone-balao-3.svg" alt=""/> Sem os bots de prioridade e de TI, as vagas seguem para o bot de estágios. As empresas que somam estrelas e os pesos da nota ficam em `configuracao/ajustavel/criterios.yaml`; os horários, em `executar/sessao.py` e em `.github/workflows/vagas.yml` (em UTC: some 3 horas ao horário de Brasília).

<img align="left" width="36" src="./assets/readme/icone-codigo.svg" alt=""/> Para testar os filtros no próprio computador, copie `configuracao/env.exemplo` para `configuracao/sensivel/.env`, preencha com os dados reais e execute:

```bash
# Clone este repositório e acesse a pasta
$ git clone https://github.com/Rhebecca-Taih/vagas-bot.git
$ cd vagas-bot

# Instale as dependências (no Windows, troque .venv/bin por .venv\Scripts)
$ python -m venv .venv
$ .venv/bin/pip install -r requirements.txt

# Execute uma busca de vagas
$ .venv/bin/python executar/buscar_vagas.py

# Envie o resumo do dia
$ .venv/bin/python executar/enviar_resumo.py
```

<br>

<h2 align="center"><samp>⋆˚✮ Stack</samp></h2>

<div align="center">
  <img src="./assets/readme/stack-python.svg" width="98" alt="Python"/>
  <img src="./assets/readme/stack-github-actions.svg" width="98" alt="GitHub Actions"/>
  <img src="./assets/readme/stack-telegram-api.svg" width="98" alt="Telegram API"/>
</div>

<br>
<br>

<div align="center">
  <samp>Feito por <a href="https://linkedin.com/in/rhebecca-tainara">Rhebecca Santos</a></samp>
  <br>
  <sub>Licença em <a href="./LICENSE">LICENSE</a></sub>
</div>

<br>

<img src="./assets/readme/rodape.svg" width="100%" alt=""/>
