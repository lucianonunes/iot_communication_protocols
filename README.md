# Simulador comparativo de protocolos IoT

**MQTT · CoAP · HTTP/HTTPS · AMQP 1.0 · WebSocket**

Disciplina *Internet das Coisas* (PGE00043/2026/2) — Programa de Pós-Graduação em
Engenharia Elétrica, UNESP · Prof. Dr. Flávio Morais · Aluno: Luciano Nunes

Repositório: `github.com/lucianonunes/iot_communication_protocols` (branch `develop`)

---

## Sumário

1. Objetivo
2. Visão geral da solução
3. Arquitetura
4. Topologia de rede, portas e segurança
5. Mensagem, sensor e registro dos dados
6. Implementação dos protocolos
7. Simulador de dispositivos
8. Receptores (servidores e consumidores)
9. Observabilidade: InfluxDB e Grafana
10. Bancada e método dos experimentos
11. Resultados
12. Bibliotecas e ferramentas
13. Qualidade de software
14. Como executar
15. Estrutura do repositório
16. Limitações e ameaças à validade
17. Referências

---

## 1. Objetivo

Este repositório contém a implementação da **Nota 3** da disciplina: um simulador próprio,
em Python e Docker, que **mede** o comportamento dos cinco protocolos de comunicação IoT
estudados nas entregas anteriores.

O Estudo Dirigido (Nota 2) comparou os protocolos apenas de forma analítica. O Quadro 2
daquele trabalho estimou os bytes necessários para enviar a leitura `23.5` ao tópico
`s/t`, e o próprio texto declarou como limitação a falta de medições reais de latência,
vazão e custo de conexão. O simulador responde a essa limitação com cinco experimentos:

| # | Pergunta | Métrica principal |
|---|---|---|
| E1 | Quantos bytes cada protocolo põe na rede por leitura? | bytes e pacotes por mensagem; custo de estabelecimento |
| E2 | Quanto custa um dispositivo que dorme entre leituras? | bytes, pacotes e "tempo de rádio" por ciclo |
| E3 | Como a latência reage à perda de pacotes? | p50, p95 e p99 com perda de 0, 1, 5 e 10% |
| E4 | Os modos de QoS garantem a entrega? | mensagens entregues / enviadas |
| E5 | Como os servidores escalam? | CPU e memória com 10, 100 e 1000 dispositivos |

A segurança é tratada como **variável experimental**: E1, E2 e E5 rodam sem e com
TLS/DTLS, sobre a mesma pilha.

Nenhuma ferramenta aberta conhecida cobre os cinco protocolos de forma uniforme
(mesma carga útil, mesmo relógio, mesma coleta). Ferramentas como Eclipse Leshan/Californium,
IoT-Flock, mqtt-simulator, emqtt-bench, Apache JMeter e Node-RED tratam um ou poucos
protocolos. Por isso o simulador foi escrito do zero.

## 2. Visão geral da solução

Princípios que garantem uma comparação justa:

- **Mesma carga útil** em todos os protocolos: uma leitura de temperatura em JSON compacto
  (54 a 97 bytes, conforme o tamanho do identificador), gerada pela mesma classe (`iotsim.message.Reading`).
- **Mesmo nome de recurso**: `sensors/<id-do-dispositivo>/temperature` é o tópico MQTT, o
  caminho HTTP/CoAP/WebSocket e a *routing key* AMQP (com `/` trocado por `.`).
- **Sensor sintético determinístico**: passeio aleatório com semente fixa, de modo que
  duas execuções produzem a mesma sequência de valores.
- **Relógio único**: todos os containers rodam na mesma VM Linux do Docker Desktop. O
  dispositivo grava o instante de envio (`sent_ns`) e o receptor, o de chegada (`recv_ns`);
  a diferença é a latência fim a fim, sem erro de sincronização entre máquinas.
- **Dados brutos como fonte**: cada envio e cada chegada viram uma linha de CSV. As figuras e
  tabelas saem desses arquivos e das capturas de pacotes; o InfluxDB serve só à visualização.
- **Configuração de rede uniforme**: todos os servidores usam `TCP_NODELAY` (ver seção 8).
- **Isolamento**: um container por servidor e um container de simulação por protocolo, para
  medir CPU e memória por protocolo e aplicar perda de pacotes por protocolo.

## 3. Arquitetura

![Arquitetura da pilha Docker Compose](docs/img/arquitetura.png)

*Figura 1 — Pilha do `compose.yaml`. Cada cor é um protocolo. Os simuladores gravam os
envios; os receptores gravam as chegadas e enviam pontos ao InfluxDB. Os rótulos das setas
mostram transporte e portas (sem TLS | com TLS).*

A pilha tem 14 containers. Os 10 containers do simulador (`*-devices`, servidores HTTP,
CoAP e WebSocket e os consumidores MQTT e AMQP) usam **uma única imagem** (`iotsim:dev`);
o comando de cada serviço define o papel.

| Serviço | Imagem | Papel |
|---|---|---|
| `mqtt-devices` | `iotsim:dev` | N dispositivos MQTT (`iotsim-device`) |
| `mosquitto` | `eclipse-mosquitto:2.0.22` | broker MQTT |
| `mqtt-consumer` | `iotsim:dev` | assina `sensors/#` e registra as chegadas |
| `coap-devices` | `iotsim:dev` | N dispositivos CoAP |
| `coap-server` | `iotsim:dev` | servidor CoAP (recurso `/sensors/...`) |
| `http-devices` | `iotsim:dev` | N dispositivos HTTP |
| `http-server` | `iotsim:dev` | API FastAPI (`POST /sensors/...`) |
| `amqp-devices` | `iotsim:dev` | N dispositivos AMQP 1.0 |
| `rabbitmq` | `rabbitmq:4.1.4-management` | broker AMQP 1.0 |
| `amqp-consumer` | `iotsim:dev` | consome a fila `iotsim.telemetry` |
| `ws-devices` | `iotsim:dev` | N dispositivos WebSocket |
| `ws-server` | `iotsim:dev` | servidor WebSocket |
| `influxdb` | `influxdb:2.7.12` | série temporal para o painel |
| `grafana` | `grafana/grafana:12.2.1` | painel de visualização |

Nos protocolos com broker (MQTT e AMQP), a latência medida cobre **dois saltos**
(dispositivo → broker → consumidor), característica do modelo publicação–assinatura. Nos
demais, cobre um salto (dispositivo → servidor).

## 4. Topologia de rede, portas e segurança

Todos os containers estão numa única rede *bridge* criada pelo Compose e se encontram pelo
nome do serviço (DNS interno do Docker). Apenas Grafana (3000), InfluxDB (8086) e o console
do RabbitMQ (15672) são publicados no host. Os protocolos usam as portas convencionais
citadas no Quadro 1 da Nota 2, exceto HTTP e WebSocket sem TLS, que escutam em 8080 e
8081. Com TLS, o arquivo `compose.tls.yaml` sobrepõe o `compose.yaml` e troca as portas e
as credenciais.

| Protocolo | Transporte | Porta sem TLS | Porta com TLS | Segurança | Autenticação |
|---|---|---|---|---|---|
| MQTT | TCP | 1883 | 8883 | TLS 1.3 | anônima (rede isolada) |
| CoAP | UDP | 5683 | 5684 | DTLS 1.2, PSK | chave pré-compartilhada |
| HTTP | TCP | 8080 | 443 | TLS 1.3 | — |
| AMQP 1.0 | TCP | 5672 | 5671 | TLS 1.3 | SASL PLAIN |
| WebSocket | TCP | 8081 | 443 | TLS 1.3 | — |

Detalhes de segurança, conferidos nas capturas do E1:

- **CA própria** gerada por `scripts/gen-certs.sh` (`make certs`): chaves ECDSA P-256, com os
  nomes dos serviços do Compose como SANs. Os clientes validam o servidor pela CA. Os
  certificados ficam em `infra/certs/` (fora do Git).
- O Mosquitto aceita TLS 1.2 ou superior (`tls_version tlsv1.2`); na prática, todos os
  protocolos sobre TCP negociaram **TLS 1.3** com `TLS_AES_256_GCM_SHA384`. Cada registro
  TLS acrescenta 22 bytes (5 de cabeçalho, 16 de tag e 1 de tipo).
- O CoAP usa **DTLS 1.2 com PSK** (`TLS_PSK_WITH_AES_128_CCM_8`) via tinydtls. Cada
  datagrama ganha 29 bytes (13 de cabeçalho, 8 de *nonce* e 8 de tag CCM-8). O transporte
  DTLS do aiocoap só aceita PSK; é também o perfil recomendado para nós restritos
  (RFC 7925).

## 5. Mensagem, sensor e registro dos dados

**Mensagem** (`src/iotsim/message.py`). Cada leitura é um objeto imutável `Reading`
serializado em JSON compacto, com chaves de uma letra:

```json
{"d":"mqtt-0003","s":17,"t":1761600000123456789,"v":23.6}
```

| Campo | Significado |
|---|---|
| `d` | identificador do dispositivo: `<protocolo>-<índice>` na pilha (ex.: `mqtt-0003`); nos experimentos, com prefixo do cenário (ex.: `e1-mqtt-qos0-0000`) |
| `s` | número de sequência do envio (começa em 0) |
| `t` | instante do envio em nanossegundos (`time.time_ns()`) |
| `v` | temperatura em °C, uma casa decimal |

A carga útil varia com o tamanho do identificador e o número de dígitos da sequência:
54–61 bytes na pilha contínua, 57–75 bytes no E1/E2, 75–90 no E3 e 82–97 no E5. Por isso o
tamanho real é gravado em cada linha (`payload_bytes`) e descontado nas métricas.

**Sensor** (`src/iotsim/sensors.py`). `TemperatureSensor` faz um passeio aleatório em torno
de 23,5 °C com passo gaussiano (desvio 0,1 °C), limitado a 15–35 °C. A semente de cada
dispositivo é `IOTSIM_SEED + índice`.

**Registro** (`src/iotsim/sink.py`). Dois CSV por protocolo em `data/<run_id>/`:

| Arquivo | Quem grava | Colunas |
|---|---|---|
| `sent_<proto>.csv` | simulador | `run_id, protocol, device_id, seq, sent_ns, ack_ns, payload_bytes, ok, error` |
| `recv_<proto>.csv` | receptor | `run_id, protocol, device_id, seq, sent_ns, recv_ns, payload_bytes` |

- `ack_ns` é o instante em que `send` terminou segundo o protocolo (PUBACK, resposta HTTP,
  liquidação AMQP etc.); no modo sonolento, inclui também o fechamento da conexão.
  `ok`/`error` indicam falha e o tipo da exceção.
- Reiniciar a pilha com o mesmo `run_id` acrescenta linhas ao mesmo CSV e o `seq` recomeça
  em 0; nesse caso, `sent_ns` distingue as execuções. Os experimentos evitam o problema
  com um prefixo de identificador próprio por execução e cruzam envios e chegadas por
  `(device_id, seq)`.
- `CsvRecorder` grava em modo *append* e **recusa** continuar um arquivo cujo cabeçalho seja
  diferente, para não misturar versões de esquema.
- O receptor grava o CSV a cada segundo e, em paralelo, envia os pontos ao InfluxDB. Uma
  falha no InfluxDB é apenas registrada em log e não interrompe a medição.

## 6. Implementação dos protocolos

Todos os protocolos implementam a mesma interface (`src/iotsim/adapters/base.py`):

```python
class ProtocolAdapter(ABC):
    async def connect(self) -> None: ...
    async def send(self, resource: str, payload: bytes) -> None: ...
    async def close(self) -> None: ...
```

`send` só retorna quando o protocolo considera o envio concluído. Uma fábrica
(`build_adapter`) escolhe o adaptador pelo valor de `IOTSIM_PROTOCOL`.

![Trocas de aplicação por leitura em regime](docs/img/fluxos_mensagens.png)

*Figura 2 — O que cada modo troca na camada de aplicação a cada leitura, já com a conexão
estabelecida. Bytes de protocolo medidos no E1 (sem TLS), excluída a carga útil.*

| Protocolo | Biblioteca cliente | Modos medidos | Quando `send` termina |
|---|---|---|---|
| MQTT 3.1.1 | aiomqtt 2.5.1 (paho-mqtt 2.1.0) | QoS 0, 1, 2 | QoS 0: ao escrever no socket; QoS 1: PUBACK; QoS 2: PUBCOMP |
| CoAP | aiocoap 0.4.17 | NON, CON | ao receber a resposta 2.04 (NON: espera no máx. 1 intervalo) |
| HTTP/1.1 | httpx 0.28.1 | POST com keep-alive | ao receber 204 No Content |
| AMQP 1.0 | python-qpid-proton 0.40.0 | pré-liquidado, liquidado | pré-liq.: buffer de saída vazio; liquidado: estado `accepted` |
| WebSocket | websockets 17.3 | quadro binário | ao entregar o quadro ao TCP |

### 6.1 MQTT

`MqttAdapter` mantém uma sessão por dispositivo com o identificador do dispositivo como
*client id* e publica no tópico `sensors/<id>/temperature` com o QoS de `IOTSIM_MQTT_QOS`.
O consumidor assina `sensors/#` com QoS 2, de modo que o QoS efetivo é o do publicador.

### 6.2 CoAP

`CoapAdapter` envia `POST coap://coap-server:5683/sensors/<id>/temperature` sobre UDP. O
tipo da mensagem vem de `transport_tuning` do aiocoap (`Reliable` = CON, `Unreliable` = NON).
Em CON a resposta chega no próprio ACK (*piggyback*); em NON, numa mensagem NON separada.
Ambos usam dois datagramas por leitura.

Particularidades tratadas no código:

- **NON sem retransmissão**: se a requisição ou a resposta se perde, o aiocoap espera a
  resposta para sempre. O adaptador espera no máximo um intervalo de envio e segue sem
  marcar erro; a entrega do NON é medida no servidor.
- **Sessão DTLS reaproveitada**: o aiocoap guarda as sessões DTLS num
  `WeakValueDictionary`. Sem uma referência forte, o coletor de lixo descartava a sessão
  entre envios e cada leitura refazia o handshake (203 sessões para 10 dispositivos). O
  adaptador guarda `response.remote`, e cada dispositivo passa a usar uma única sessão.
- **Credencial PSK** associada à URI completa com porta (`coaps://host:5684/*`); sem a porta,
  o aiocoap não encontra a credencial.

### 6.3 HTTP

`HttpAdapter` usa um `httpx.AsyncClient` por dispositivo, com conexão persistente
(keep-alive), e envia `POST /sensors/<id>/temperature` com `Content-Type: application/json`.
O servidor responde `204 No Content`. O httpx envia cabeçalhos (229 bytes) e corpo em
segmentos TCP separados, o que resulta em 5 pacotes por leitura — efeito da
biblioteca, não do protocolo.

### 6.4 AMQP 1.0

`AmqpAdapter` abre conexão, sessão e enlace com o RabbitMQ 4 e envia ao endereço v2
`/exchanges/amq.topic/sensors.<id>.temperature`. O destino é fixado no *attach* do enlace,
e não em cada mensagem, como previsto no Quadro 2 da Nota 2. A fila `iotsim.telemetry` está
ligada a `sensors.#`.

- **Liquidado** (`AtLeastOnce`): `send` bloqueia até o broker liquidar a entrega
  (`accepted`).
- **Pré-liquidado** (`AtMostOnce`): a entrega nasce liquidada e o proton não faz E/S no
  `send`. O adaptador espera o buffer de saída esvaziar (`transport.pending() == 0`); sem
  isso, a mensagem só sairia na operação seguinte.
- O cliente proton é síncrono (`BlockingConnection`). Cada dispositivo roda numa thread
  exclusiva (`ThreadPoolExecutor` de 1 trabalhador), chamada a partir do laço asyncio.
- O RabbitMQ carrega usuário, fila e *binding* de um arquivo de definições gerado na
  inicialização (`infra/rabbitmq/entrypoint.sh`), para a senha não ficar no repositório.

### 6.5 WebSocket

`WsAdapter` abre a conexão no primeiro envio, com o recurso no caminho da URI
(`ws://ws-server:8081/sensors/<id>/temperature`), e envia um quadro binário por leitura.
A compressão `permessage-deflate` está desativada para que os quadros sejam comparáveis ao
Quadro 2. O WebSocket não tem confirmação de aplicação: o envio termina quando o quadro
é entregue ao TCP.

## 7. Simulador de dispositivos

`iotsim-device` (`src/iotsim/devices/runner.py`) executa N dispositivos de um protocolo
como tarefas asyncio num único processo (`asyncio.TaskGroup`). Cada dispositivo:

1. **Espera uma defasagem inicial** determinística entre 0 e um intervalo, antes de
   conectar. Sem ela, 1000 conexões simultâneas transbordavam a fila de conexões pendentes
   dos servidores (backlog de 128 no RabbitMQ).
2. **Conecta** com até 5 tentativas; após a *n*-ésima falha espera 2ⁿ s (2, 4, 8, 16 e
   32 s) e, esgotadas as tentativas, desiste.
3. **Envia uma leitura por intervalo** com agendamento sem deriva: o envio *k* ocorre em
   `início + k × intervalo`. Se um envio atrasar além do instante seguinte, as leituras
   vencidas são descartadas em vez de enviadas em rajada.
4. **Limita cada envio** a `IOTSIM_SEND_TIMEOUT_S` (10 s por padrão; 100 s no E3, acima dos
   83 s que o CoAP CON leva para desistir).
5. **Reconecta** após uma falha de envio.

Modos especiais:

- `IOTSIM_SLEEPY=true` (E2): a cada leitura, cria o adaptador, conecta, envia e fecha. O
  `sent_ns` marca o despertar e inclui o handshake.
- `IOTSIM_MAX_MESSAGES=N` (E1–E5): cada dispositivo para após N envios, de modo que todos
  os cenários enviam exatamente o mesmo número de mensagens.

## 8. Receptores (servidores e consumidores)

| Receptor | Implementação | Detalhes |
|---|---|---|
| `mqtt-consumer` | aiomqtt | assina `sensors/#` com QoS 2; reconecta após 2 s se cair |
| `coap-server` | aiocoap, recurso `PathCapable` | aceita qualquer subcaminho de `/sensors`; responde 2.04 Changed |
| `http-server` | FastAPI + uvicorn | `POST /sensors/{path}` → 204; `GET /health` para o *healthcheck* |
| `amqp-consumer` | python-qpid-proton | lê `/queues/iotsim.telemetry` com 500 créditos; `accept` após repassar a leitura ao registro |
| `ws-server` | websockets | fecha com código 1008 se o caminho não começar com `/sensors/` |

- Nos consumidores MQTT e AMQP, mensagens inválidas são descartadas (no AMQP, rejeitadas)
  em vez de derrubar o consumidor. Os servidores HTTP, CoAP e WebSocket não validam a
  carga: o simulador só envia leituras válidas.
- No CoAP com DTLS, o aiocoap exige o transporte `tinydtls_server`, não aceita *bind* em
  `0.0.0.0` (o servidor usa o IP do container) e soma 1 à porta de *bind* (5683 → 5684).
- **`TCP_NODELAY` em todos os servidores.** RabbitMQ, uvicorn, websockets e aiocoap já o
  usam por padrão; no Mosquitto foi preciso ativar `set_tcp_nodelay true`. Sem isso, o
  Mosquitto retinha o CONNACK até o ACK atrasado do cliente, somando cerca de 40 ms a cada
  conexão TLS (efeito do algoritmo de Nagle, não do MQTT).
- O Mosquitto roda sem persistência e sem limite de mensagens em trânsito
  (`max_inflight_messages 0`), para não limitar a vazão no E5.

## 9. Observabilidade: InfluxDB e Grafana

Cada receptor grava, além do CSV, um ponto por mensagem na *measurement* `telemetry` do
InfluxDB, com as *tags* `run_id`, `protocol` e `device_id` e os campos `seq`, `value`,
`latency_ms` e `payload_bytes`. O Grafana é provisionado automaticamente
(`infra/grafana/provisioning/`) com a fonte de dados Flux e o painel
**IoT Protocols — Visão geral** (`infra/grafana/dashboards/overview.json`), que atualiza a
cada 5 s e permite escolher a execução (`run_id`).

![Painel do Grafana: latência p50 e p95 por protocolo](docs/img/grafana_dashboard.png)

*Figura 3 — Painel do Grafana com a pilha em execução contínua (`make up`, sem TLS,
10 dispositivos por protocolo, 1 leitura/s, MQTT QoS 0, CoAP NON, AMQP liquidado),
últimos 5 minutos. A latência mediana fica abaixo de 5 ms; os picos isolados são
mensagens atrasadas pontualmente.*

![Painel do Grafana: mensagens recebidas por segundo](docs/img/grafana_vazao.png)

*Figura 4 — Vazão recebida por protocolo (janelas de 10 s): 10 mensagens/s em todos,
como esperado para 10 dispositivos a 1 leitura/s.*

O painel serve para acompanhar a execução. Os números dos experimentos (seção 11) vêm dos
CSV e das capturas, não do InfluxDB.

## 10. Bancada e método dos experimentos

Os experimentos são scripts Python (`src/iotsim/experiments/`) que controlam o Docker a
partir do host. Para isolar o tráfego de um protocolo, E1–E4 **não usam as frotas da
pilha**: sobem um único dispositivo num container próprio, ligado à rede do Compose.

![Bancada dos experimentos](docs/img/bancada.png)

*Figura 5 — À esquerda, E1–E4: o tshark roda no mesmo namespace de rede do dispositivo e
grava só o tráfego com o servidor; no E3/E4, o `tc netem` descarta pacotes. À direita, E5:
CPU e memória lidas do cgroup v2 de cada container.*

### 10.1 Cenários

| Cenário | Protocolo | Configuração |
|---|---|---|
| `mqtt-qos0`, `mqtt-qos1` (`mqtt-qos2` só no E3) | MQTT | `IOTSIM_MQTT_QOS` |
| `coap-non`, `coap-con` | CoAP | `IOTSIM_COAP_CONFIRMABLE` |
| `http` | HTTP | POST com keep-alive |
| `amqp-presettled`, `amqp-settled` | AMQP 1.0 | `IOTSIM_AMQP_CONFIRM` |
| `ws` | WebSocket | quadro binário |

Com TLS, cada cenário ganha o sufixo `-tls` e usa a porta segura da seção 4.

### 10.2 Método de cada experimento

**E1 — bytes por mensagem** (`make e1`). 30 mensagens por cenário, uma por segundo. As
métricas de regime usam as mensagens 2 a 29: a primeira pode carregar o handshake e a
última, o encerramento. O custo de estabelecimento é o total de bytes antes do segundo envio
menos uma mensagem em regime; assim ele é comparável entre protocolos que conectam antes do
primeiro envio (MQTT, AMQP) e os que conectam no primeiro envio (HTTP, WebSocket,
CoAP/DTLS). O overhead de aplicação é a carga L4 do dispositivo para o servidor menos a
carga útil.

**E2 — dispositivo sonolento** (`make e2`). `IOTSIM_SLEEPY=true`, 20 ciclos com intervalo de
3 s. Ciclo *k* = do despertar *k* ao despertar *k*+1; o primeiro ciclo (partida a frio) é
descartado. "Tempo de rádio" = do primeiro ao último pacote do ciclo, uma aproximação do
tempo em que o rádio de um dispositivo real ficaria ligado.

**E3/E4 — latência e entrega sob perda** (`make e3`). 100 mensagens por cenário e nível de
perda (0, 1, 5 e 10%), sem TLS. A perda é aplicada nos dois sentidos com `tc netem` e
semente fixa: na saída do dispositivo e na saída do servidor, filtrada pelo IP do
dispositivo (prio de 4 bandas + filtro u32). Esse arranjo foi necessário porque o kernel do
Docker Desktop não tem o módulo `ifb`. Só pacotes IP são descartados; perder ARP faria o envio
falhar por falta de rota, um artefato. Entrega = mensagens distintas no receptor ÷
enviadas; a latência usa a primeira chegada de cada mensagem e as duplicatas são contadas.

**E5 — escala** (`make e5`). Um modo por protocolo (MQTT QoS 1, CoAP CON, HTTP, AMQP
liquidado, WebSocket), 10, 100 e 1000 dispositivos a 1 leitura/s, sem e com TLS. Cada
ponto tem 60 s de aquecimento e 60 s de medição. A CPU vem de `cpu.stat` (`usage_usec`) e a
memória de `memory.current` (amostrada a cada 5 s), no cgroup v2 do servidor, do
consumidor (nos brokers) e do próprio simulador, para verificar se o simulador satura.
Antes de cada cenário mede-se a linha de base ociosa (20 s). Entrega e latência consideram
só as mensagens enviadas dentro da janela de medição. As frotas `*-devices` ficam paradas
durante o E5.

### 10.3 Rodadas canônicas

As rodadas usadas nas figuras e tabelas estão em `analysis/runs.toml`; os pontos
descartados ficam registrados ali com o motivo. `make report` lê esse arquivo e gera
`results/report/` (figuras PDF/PNG e tabelas CSV/LaTeX). O diretório `results/`, com os
CSV brutos e os `.pcap`, não é versionado.

| Experimento | Rodadas |
|---|---|
| E1 | `e1-plain-20261023-230719`, `e1-tls-20261023-231337`; MQTT refeito em `e1-plain-20261024-082935` e `e1-tls-20261024-082729` |
| E2 | `e2-plain-20261024-083047`, `e2-tls-20261024-081838` |
| E3/E4 | `e3-20261027-104248` |
| E5 | `e5-plain-20261027-125136`, `e5-plain-20261027-152048`, `e5-tls-20261027-144635` |

No E5, o ponto CoAP CON com 10 dispositivos da rodada `125136` foi descartado: o Mac entrou
em repouso durante a janela de medição; o ponto foi refeito na rodada `152048`.

## 11. Resultados

Valores das rodadas canônicas (seção 10.3). Bytes "na rede" contam o quadro Ethernet
completo nos dois sentidos. Medições em ambiente local, numa única rodada por
experimento (ver seção 16).

### 11.1 E1 — bytes por mensagem

| Cenário | Pacotes/msg (sem / com TLS) | Bytes/msg na rede (sem / com TLS) | Overhead de aplicação, B (sem / com) | Estabelecimento, B (sem / com) |
|---|---|---|---|---|
| MQTT QoS 0 | 2 | 238 / 268 | 41 / 67 | 512 / 3440 |
| MQTT QoS 1 | 3 | 310 / 362 | 43 / 69 | 512 / 3407 |
| CoAP NON | 2 | 211 / 277 | 57 / 90 | 0 / 899 |
| CoAP CON | 2 | 211 / 277 | 57 / 90 | 0 / 899 |
| HTTP | 5 | 700 / 769 | 229 / 272 | 279 / 2572 |
| AMQP pré-liquidado | 2 | 238 / 264 | 35,7 / 57,7 | 2420 / 4577 |
| AMQP liquidado | 3 | 324 / 372 | 34,7 / 56,7 | 2407 / 4562 |
| WebSocket | 2,25 / 2,21 | 213 / 240 | 6,7 / 30,3 | 887 / 3224 |

![E1: bytes por mensagem na rede](docs/img/e1_bytes_por_mensagem.png)

*Figura 6 — Bytes por mensagem em regime. Fora o HTTP, os protocolos ficam entre 210 e
372 bytes: os cabeçalhos Ethernet/IP/TCP (cerca de 66 bytes por pacote) pesam mais que o
cabeçalho de aplicação.*

![E1: custo de estabelecimento](docs/img/e1_estabelecimento.png)

*Figura 7 — Custo de estabelecimento da conexão. O CoAP sem DTLS não tem conexão (0 B); o
AMQP é o mais caro (conexão, sessão e enlace); o TLS 1.3 acrescenta de 2,2 a 2,9 kB.*

![E1: overhead medido x Quadro 2](docs/img/e1_overhead_vs_quadro2.png)

*Figura 8 — Overhead de aplicação medido × estimado no Quadro 2 da Nota 2. A diferença no
MQTT e no CoAP vem quase toda do tópico: o Quadro 2 usou `s/t` (3 bytes) e o simulador usa
`sensors/e1-mqtt-qos0-0000/temperature` (37 bytes). No CoAP, o aiocoap ainda acrescenta
Uri-Host e um token de 2 bytes. No HTTP, o gráfico usa o cenário mínimo do Quadro 2 (51 B);
o cenário "usual" estimou 225 B de overhead, próximo dos 229 B medidos, embora com
cabeçalhos diferentes (o Quadro 2 incluía Authorization, e o httpx envia Accept e
Accept-Encoding).*

Conferência byte a byte (sem TLS):

- **MQTT**: PUBLISH = 2 (cabeçalho fixo) + 2 (tamanho do tópico) + 37 (tópico) = 41 B; o
  QoS 1 soma 2 B de *packet id* e um PUBACK de 4 B na volta.
- **CoAP**: 4 (cabeçalho) + 2 (token) + 12 (Uri-Host) + 38 (três Uri-Path) + 1 (marcador
  de carga) = 57 B.
- **HTTP**: 229 B de cabeçalhos (Host, Accept, Accept-Encoding, Connection, User-Agent,
  Content-Type, Content-Length).
- **AMQP**: o *transfer* de 27 B do Quadro 2 + 8 B de seções *header* e *properties* vazias,
  que o proton sempre envia; +1 B quando a *delivery-tag* passa a ter 2 dígitos.
- **WebSocket**: 2 B de cabeçalho + 4 B de máscara = 6 B, igual ao Quadro 2; o restante
  (~0,7 B) são *pings* de keep-alive amortizados.

### 11.2 E2 — dispositivo sonolento

| Cenário | Bytes/ciclo (sem / com TLS) | Pacotes/ciclo (sem / com) | Tempo de rádio, mediana em ms (sem / com) |
|---|---|---|---|
| MQTT QoS 0 | 951 / 3859 | 12 / 18 | 1,8 / 6,2 |
| MQTT QoS 1 | 1026 / 3976 | 13,1 / 19,1 | 2,1 / 5,9 |
| CoAP NON | 211 / 1423 | 2 / 15 | 1,1 / 2,7 |
| CoAP CON | 211 / 1424 | 2 / 15 | 1,4 / 2,7 |
| HTTP | 1178 / 3475 | 12 / 16 | 3,4 / 6,3 |
| AMQP pré-liquidado | 2950 / 5344 | 25 / 29 | 3,5 / 4,7 |
| AMQP liquidado | 2957 / 5373 | 25 / 29 | 3,8 / 5,3 |
| WebSocket | 1443 / 4096 | 14 / 22 | 2,7 / 6,6 |

![E2: bytes por ciclo](docs/img/e2_bytes_por_ciclo.png)

*Figura 9 — Bytes por ciclo de um dispositivo que conecta, envia uma leitura e desconecta.*

Sem segurança, o CoAP gasta 211 B e 2 pacotes por ciclo: 4,5× menos que o MQTT e 14× menos
que o AMQP, pois não há conexão a abrir. Com segurança, CoAP + DTLS-PSK gasta 1423 B contra
3475–5373 B dos protocolos sobre TCP + TLS 1.3 (2,4 a 3,8× menos), porque a PSK dispensa
certificados e o UDP dispensa o handshake do TCP. Os modos com confirmação (QoS 1, CON,
liquidado) quase não mudam o custo: o estabelecimento domina. Os dados confirmam a
afirmação da Nota 2 de que dispositivos sonolentos favorecem o CoAP.

### 11.3 E3/E4 — latência e entrega sob perda de pacotes

| Cenário | p50 / p95 / p99 a 0% (ms) | p50 / p95 / p99 a 10% (ms) | Entrega a 10% |
|---|---|---|---|
| MQTT QoS 0 | 1,0 / 2,0 / 3,0 | 1,3 / 207,7 / 210,3 | 100% |
| MQTT QoS 1 | 1,0 / 1,7 / 2,1 | 1,1 / 259,0 / 314,5 | 100% |
| MQTT QoS 2 | 1,8 / 2,7 / 2,9 | 2,7 / 427,8 / 438,1 | 100% |
| CoAP NON | 2,5 / 3,8 / 20,0 | 2,7 / 3,9 / 11,2 | 90% |
| CoAP CON | 2,6 / 4,0 / 4,3 | 3,7 / 2505,8 / 2773,2 | 100% |
| HTTP | 1,9 / 4,6 / 11,6 | 3,0 / 9,6 / 11,8 | 100% |
| AMQP pré-liquidado | 2,5 / 3,9 / 4,9 | 2,7 / 211,1 / 214,5 | 100% |
| AMQP liquidado | 2,8 / 26,8 / 79,8 | 3,3 / 10,9 / 230,9 | 100% |
| WebSocket | 0,7 / 1,3 / 2,0 | 0,6 / 205,7 / 210,7 | 100% |

![E3: latência p95 e p99 sob perda](docs/img/e3_latencia.png)

*Figura 10 — Latência p95 e p99 (escala logarítmica) por nível de perda, um modo por
protocolo.*

![E4: entrega sob perda](docs/img/e4_entrega.png)

*Figura 11 — Entrega por cenário e nível de perda. Só o CoAP NON, que não retransmite,
perde mensagens (99, 95 e 90%, praticamente a taxa do netem).*

- Sobre TCP, todas as mensagens chegam, inclusive no MQTT QoS 0 e no AMQP pré-liquidado,
  porque o TCP retransmite. As garantias de QoS só fazem diferença quando a conexão cai.
- A cauda sobre TCP é o RTO mínimo do Linux (~200 ms), que dobra em perdas consecutivas
  (0,41 s e 0,82 s). O MQTT QoS 2 tem dois saltos e mais trocas, e chega a ~430 ms.
- O CoAP CON chega a 2,5–2,8 s: o `ACK_TIMEOUT` do CoAP é de 2 a 3 s (RFC 7252).
- O HTTP tem cauda baixa porque a medição é no servidor: quando a resposta 204 se perde,
  quem retransmite é o dispositivo, mas o POST já chegou.
- O p95/p99 do AMQP liquidado a 0% vem de um único atraso de 429 ms (seq 9). Repetido
  isoladamente, o cenário deu p50 2,8 / p95 4,7 / p99 6,0 ms: ruído de execução.

### 11.4 E5 — escala

| Cenário | CPU do servidor, % de 1 núcleo (10 / 100 / 1000) | Memória, MiB (10 / 100 / 1000) | p95, ms (10 / 100 / 1000) |
|---|---|---|---|
| MQTT QoS 1 | 0,4 / 1,7 / 4,5 | 10 / 11 / 14 | 2,2 / 2,2 / 2,5 |
| MQTT QoS 1 (TLS) | 0,6 / 2,7 / 6,1 | 10 / 12 / 37 | 2,5 / 2,9 / 2,3 |
| CoAP CON | 1,9 / 8,5 / 20,3 | 63 / 91 / 371 | 5,7 / 5,3 / 4,5 |
| CoAP CON (DTLS) | 1,3 / 8,4 / 22,7 | 61 / 87 / 340 | 2,7 / 3,0 / 4,0 |
| HTTP | 4,9 / 11,4 / 22,9 | 76 / 78 / 102 | 3,2 / 4,1 / 7,4 |
| HTTPS | 4,3 / 11,2 / 23,0 | 79 / 106 / 392 | 3,3 / 4,1 / 9,3 |
| AMQP liquidado | 7,7 / 19,0 / — | 239 / 261 / — | 4,2 / 5,6 / — |
| AMQP liquidado (TLS) | 7,5 / 19,6 / — | 236 / 261 / — | 3,7 / 6,9 / — |
| WebSocket | 0,7 / 3,2 / 15,3 | 59 / 61 / 86 | 0,9 / 0,8 / 0,8 |
| WebSocket (TLS) | 0,8 / 3,9 / 16,5 | 62 / 88 / 368 | 1,0 / 1,0 / 1,3 |

![E5: CPU e memória do servidor](docs/img/e5_escala.png)

*Figura 12 — CPU e memória do servidor por número de dispositivos (linha cheia: sem TLS;
tracejada: com TLS/DTLS). Nos brokers, o consumidor é medido à parte (MQTT: 1,0 / 5,0 /
12,7% de CPU sem TLS; AMQP: 1,6 / 9,4%).*

- Entrega de 100% em todos os pontos, com a vazão no alvo (CoAP com 1000 dispositivos:
  992 msg/s).
- O **Mosquitto** é de longe o mais leve: 1000 dispositivos com 4,5% de CPU e 14 MiB
  (37 MiB com TLS).
- O **RabbitMQ** tem custo fixo alto (6% de CPU e ~235 MiB ocioso) e o maior custo por
  mensagem: 19% de CPU com 100 dispositivos.
- O **TLS** quase não muda a CPU dos servidores, mas multiplica a memória com 1000 conexões
  (HTTPS 102 → 392 MiB, WSS 86 → 368 MiB): é o estado de sessão TLS por conexão.
- O **CoAP** usa memória crescente (371 MiB com 1000 dispositivos) mesmo sem conexão;
  atribuímos ao estado que o aiocoap mantém por par remoto (trocas e deduplicação), o que
  não foi isolado com um perfil de memória.
- Os servidores em Python (uvicorn, aiocoap, websockets) usam 15–23% de CPU com
  1000 msg/s, contra 4,5% do Mosquitto, escrito em C: a linguagem da implementação pesa.
- O simulador nunca saturou (máximo de 51% de CPU, com HTTP e 1000 dispositivos).

## 12. Bibliotecas e ferramentas

Versões efetivamente usadas nas medições, em outubro de 2026 (imagem Docker e `uv.lock`).

**Ambiente**

| Item | Versão |
|---|---|
| Host | Apple M3 Pro, 11 núcleos, 18 GiB, macOS 27.0.1 |
| Docker Desktop | Docker 29.9.2, Compose v5, VM Linux 7.0.14-linuxkit (aarch64) |
| Imagem base | `python:3.12-slim-bookworm` (Python 3.12.15, OpenSSL 3.0.22) |
| Gerenciador de pacotes | uv 0.11.19 |

**Bibliotecas do simulador (runtime)**

| Biblioteca | Versão | Uso |
|---|---|---|
| aiomqtt (paho-mqtt) | 2.5.1 (2.1.0) | cliente MQTT assíncrono |
| aiocoap | 0.4.17 | cliente e servidor CoAP |
| DTLSSocket (tinydtls) | 0.2.3 | DTLS 1.2 PSK do CoAP (extra `dtls`) |
| httpx | 0.28.1 | cliente HTTP/1.1 assíncrono |
| FastAPI + uvicorn | 0.161.1 + 0.54.0 | servidor HTTP |
| python-qpid-proton | 0.40.0 | cliente AMQP 1.0 (compilado com OpenSSL e Cyrus SASL) |
| websockets | 17.3 | cliente e servidor WebSocket |
| pydantic-settings (pydantic) | 2.16.1 (2.14.1) | configuração tipada por variáveis `IOTSIM_*` |
| influxdb-client | 1.50.0 | escrita assíncrona no InfluxDB |

**Infraestrutura e medição**

| Ferramenta | Versão | Uso |
|---|---|---|
| Eclipse Mosquitto | 2.0.22 | broker MQTT |
| RabbitMQ | 4.1.4 (management) | broker AMQP 1.0 nativo |
| InfluxDB | 2.7.12 | série temporal para o painel |
| Grafana | 12.2.1 | painel de visualização |
| tshark (nicolaka/netshoot) | 4.4.6 (v0.14) | captura de pacotes (E1–E4) |
| tc netem | kernel da VM | perda de pacotes (E3/E4) |
| OpenSSL (host) | 3.6.1 | CA própria e certificados (`scripts/gen-certs.sh`) |

**Desenvolvimento e análise**

| Ferramenta | Versão | Uso |
|---|---|---|
| ruff | 0.17.2 | formatação e lint |
| mypy | 2.4.0 (modo `strict`) | verificação de tipos |
| pytest + pytest-asyncio | 9.1.1 + 1.4.0 | testes |
| pre-commit | 4.7.0 | ganchos antes de cada commit |
| matplotlib | 3.11.2 | figuras do relatório e deste README |
| GitHub Actions | — | integração contínua |

## 13. Qualidade de software

- **Layout `src/`** com pacote tipado (`py.typed`), empacotado pelo `uv_build`; dependências
  travadas em `uv.lock`.
- **Configuração tipada** com pydantic-settings: cada parâmetro tem tipo, faixa válida e
  descrição; nenhuma credencial no código (`.env`, fora do Git; `.env.example` como modelo).
- **Interface única** (`ProtocolAdapter`) e fábrica por protocolo: acrescentar um protocolo
  não altera o simulador nem os experimentos.
- **Imagem Docker em dois estágios**: o primeiro compila proton e DTLSSocket; o final leva
  só as bibliotecas de runtime e roda com usuário sem privilégios (`uid 1000`).
- **Testes**: 31 testes (29 passam localmente; os 2 de integração AMQP exigem um broker em
  `IOTSIM_TEST_AMQP_URL`). Cobrem mensagem e sensor, gravação CSV, agendamento, falhas de
  envio, tempo limite e modo sonolento do simulador; adaptador CoAP (CON, NON sem resposta)
  e servidores HTTP e WebSocket; TLS (adaptadores HTTPS e WSS, rejeição de CA não
  confiável, PSK obrigatória no CoAP); cálculo das métricas de E1–E5 e geração do
  relatório.
- **CI** (`.github/workflows/ci.yml`): ruff, mypy, pytest e construção da imagem Docker, em
  *push* na `main` e em *pull requests* (*pushes* na `develop` não disparam o CI).
- **pre-commit**: espaços, fim de arquivo, YAML/JSON, arquivos grandes, ruff e mypy.

```bash
make check   # ruff format --check + ruff check + mypy --strict + pytest
```

## 14. Como executar

Requisitos: Docker com Compose v2+, [uv](https://docs.astral.sh/uv/) e Python 3.12.

```bash
make install   # dependências + hooks de pre-commit
make up        # pilha sem TLS (cria .env a partir do .env.example e gera os certificados)
make up-tls    # pilha com TLS/DTLS em todos os protocolos
make logs      # acompanha os logs
make down      # para a pilha (mantém os volumes)
make clean     # para a pilha e apaga volumes e data/
```

Acessos locais:

- Grafana: `http://localhost:3000` (usuário e senha do `.env`) → pasta *IoT Protocols*.
- InfluxDB: `http://localhost:8086`.
- Console do RabbitMQ: `http://localhost:15672` (`AMQP_USER` / `AMQP_PASSWORD`).
- Dados brutos: `data/<IOTSIM_RUN_ID>/`.

Parâmetros da pilha (`.env`):

| Variável | Padrão | Efeito |
|---|---|---|
| `IOTSIM_RUN_ID` | `dev` | pasta dos CSV e *tag* no InfluxDB |
| `IOTSIM_DEVICES` | 10 | dispositivos por protocolo |
| `IOTSIM_INTERVAL_S` | 1.0 | intervalo entre leituras (s) |
| `IOTSIM_SEED` | 42 | semente dos sensores e das defasagens |
| `IOTSIM_MQTT_QOS` | 0 | QoS do MQTT (0, 1 ou 2) |
| `IOTSIM_COAP_CONFIRMABLE` | false | CoAP CON (`true`) ou NON (`false`) |
| `IOTSIM_AMQP_CONFIRM` | true | AMQP liquidado (`true`) ou pré-liquidado (`false`) |
| `IOTSIM_LOG_LEVEL` | INFO | nível de log |

Experimentos e relatório:

```bash
make e1       # bytes na rede: sem e com TLS (troca o modo da pilha)
make e2       # dispositivo sonolento: sem e com TLS
make e3       # latência e entrega sob perda de 0, 1, 5 e 10% (sem TLS)
make e5       # escala com 10, 100 e 1000 dispositivos: sem e com TLS
make report   # figuras e tabelas em results/report/, a partir de analysis/runs.toml
```

Medições longas (E3 e E5 levam mais de uma hora) devem rodar com o computador impedido de
entrar em repouso (no macOS, `caffeinate`, com a tampa aberta e o carregador ligado).

Figuras deste README:

```bash
uv run python docs/diagramas/gerar.py   # diagramas e gráficos E1/E4 (requer make report)
# capturas do Grafana (pilha no ar; Playwright usado só para isto, fora das dependências)
uv run --no-project --with playwright python -I docs/diagramas/grafana_shots.py .env /tmp/shots
```

## 15. Estrutura do repositório

```
src/iotsim/
  config.py          configuração tipada (pydantic-settings), portas padrão
  message.py         Reading: mensagem comum a todos os protocolos
  sensors.py         sensor sintético determinístico
  sink.py            CsvRecorder e ReceiveSink (CSV + InfluxDB)
  adapters/          ProtocolAdapter e um adaptador por protocolo
  devices/           runner.py (frota asyncio) e cli.py (iotsim-device)
  servers/           receptores: http, coap, ws, mqtt_consumer, amqp_consumer
  experiments/       capture.py (bancada), metrics.py, e1_bytes, e2_sleepy,
                     e3_loss, e5_scale, report.py
analysis/runs.toml   rodadas canônicas e pontos descartados
infra/               mosquitto/, rabbitmq/, grafana/ (provisionamento e painel),
                     certs/ (gerado por make certs; fora do Git)
scripts/gen-certs.sh CA própria e certificado do servidor
tests/               testes unitários e de integração
docs/                diagramas/ (gerar.py, grafana_shots.py) e img/ (figuras do README)
compose.yaml         pilha sem TLS
compose.tls.yaml     sobreposição com TLS/DTLS
Dockerfile           imagem única (multi-stage) dos simuladores e receptores
Makefile             atalhos de instalação, pilha, experimentos e relatório
```

## 16. Limitações e ameaças à validade

- **Implementação × protocolo.** Parte das diferenças vem das bibliotecas e da linguagem,
  não do protocolo: o httpx divide o POST em dois segmentos; o aiocoap acrescenta Uri-Host e
  guarda estado de deduplicação; os servidores em Python gastam mais CPU que o Mosquitto,
  escrito em C.
- **AMQP limitado a 100 dispositivos no E5.** Cada `BlockingConnection` do qpid-proton cria
  dois contextos OpenSSL, mesmo sem TLS (~16 ms de CPU cada). Com centenas de conexões em
  paralelo, o cliente satura antes do broker (1000 conexões: mediana de 87 s para
  conectar). Contornar exigiria um reator proton único em vez de uma thread por
  dispositivo.
- **CoAP com DTLS só com PSK**: o aiocoap/tinydtls não oferece certificados X.509, ao
  contrário dos demais protocolos.
- **Ambiente local**: rede virtual de uma única máquina, sem atraso de propagação nem
  limite de banda; as latências absolutas são menores que numa rede real. E3/E4 variam só a
  perda, sem atraso fixo.
- **Rodada única** por experimento. O outlier do AMQP liquidado a 0% de perda (seção 11.3)
  mostra o efeito de ruído; repetições permitiriam intervalos de confiança.
- **Tempo de rádio** (E2) é uma aproximação pelo tráfego; não há medição de energia.
- **Sem hardware.** O trabalho usa somente simulação; medir em microcontroladores (por
  exemplo, ESP32) fica como trabalho futuro.

## 17. Referências

- OASIS. *MQTT Version 3.1.1* (2014) e *MQTT Version 5.0* (2019).
- IETF. RFC 7252 — *The Constrained Application Protocol (CoAP)*, 2014.
- IETF. RFC 7925 — *TLS/DTLS Profiles for the Internet of Things*, 2016.
- IETF. RFC 7967 — *CoAP Option for No Server Response*, 2016.
- IETF. RFC 9110 / RFC 9112 — *HTTP Semantics* e *HTTP/1.1*, 2022.
- OASIS. *Advanced Message Queuing Protocol (AMQP) Version 1.0*, 2012 (ISO/IEC 19464:2014).
- IETF. RFC 6455 — *The WebSocket Protocol*, 2011.
- IETF. RFC 8446 — *TLS 1.3*, 2018; RFC 6347 — *DTLS 1.2*, 2012.
- IETF. RFC 7228 — *Terminology for Constrained-Node Networks*, 2014.
- Nunes, L. *Protocolos de Comunicação em IoT* — Revisão Bibliográfica (Nota 1) e Estudo
  Dirigido (Nota 2), PGE00043, UNESP, 2026.
