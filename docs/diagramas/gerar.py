"""Gera os diagramas e gráficos complementares do README (docs/img/).

Uso: ``uv run python docs/diagramas/gerar.py`` (requer ``make report`` antes, pois os
gráficos de resultados leem ``results/report/*.csv``). Paleta e estilo são os mesmos das
figuras do artigo (``iotsim.experiments.report``).
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.axes import Axes
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

from iotsim.experiments.report import COLOR, INK, INK_2

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "img"
DPI = 220
WIDTH_IN = 7.0  # largura útil de uma página A4 com margens de ~2 cm
PANEL = "#f4f3ef"
EDGE = "#c9c7c1"
NEUTRAL = "#ecebe6"


def tint(hex_color: str, amount: float = 0.80) -> str:
    """Mistura a cor com branco (fundo claro das caixas)."""
    r, g, b = (int(hex_color[i : i + 2], 16) for i in (1, 3, 5))
    mix = [round(c + (255 - c) * amount) for c in (r, g, b)]
    return "#{:02x}{:02x}{:02x}".format(*mix)


def canvas(height_in: float, xlim: float = 100, ylim: float = 60) -> tuple[plt.Figure, Axes]:
    fig, ax = plt.subplots(figsize=(WIDTH_IN, height_in))
    ax.set_xlim(0, xlim)
    ax.set_ylim(0, ylim)
    ax.axis("off")
    fig.subplots_adjust(0, 0, 1, 1)
    return fig, ax


def box(
    ax: Axes,
    x: float,
    y: float,
    w: float,
    h: float,
    text: str,
    color: str | None = None,
    *,
    fill: str | None = None,
    size: float = 7.5,
    bold_first: bool = True,
    style: str = "round,pad=0.02,rounding_size=1.2",
    lw: float = 1.0,
    ls: str = "-",
) -> tuple[float, float, float, float]:
    """Caixa com texto centralizado; a primeira linha fica em negrito."""
    edge = color or INK_2
    face = fill or (tint(color) if color else "white")
    ax.add_patch(
        FancyBboxPatch((x, y), w, h, boxstyle=style, fc=face, ec=edge, lw=lw, ls=ls, zorder=2)
    )
    lines = text.split("\n")
    if bold_first and len(lines) > 1:
        ax.text(
            x + w / 2,
            y + h / 2,
            lines[0] + "\n" * (len(lines) - 1),
            ha="center",
            va="center",
            fontsize=size,
            fontweight="bold",
            color=INK,
            zorder=3,
            linespacing=1.25,
        )
        ax.text(
            x + w / 2,
            y + h / 2,
            "\n" + "\n".join(lines[1:]),
            ha="center",
            va="center",
            fontsize=size - 0.5,
            color=INK_2,
            zorder=3,
            linespacing=1.25,
        )
    else:
        ax.text(
            x + w / 2,
            y + h / 2,
            text,
            ha="center",
            va="center",
            fontsize=size,
            color=INK,
            zorder=3,
            linespacing=1.25,
        )
    return x, y, w, h


def panel(ax: Axes, x: float, y: float, w: float, h: float, title: str, *, dashed: bool = False):
    ax.add_patch(
        FancyBboxPatch(
            (x, y),
            w,
            h,
            boxstyle="round,pad=0.02,rounding_size=1.5",
            fc="none" if dashed else PANEL,
            ec=EDGE if not dashed else "#9a9893",
            lw=0.9,
            ls="--" if dashed else "-",
            zorder=0,
        )
    )
    ax.text(
        x + 1.2,
        y + h - 1.2,
        title,
        ha="left",
        va="top",
        fontsize=7,
        color=INK_2,
        style="italic",
        zorder=1,
    )


def arrow(
    ax: Axes,
    p: tuple[float, float],
    q: tuple[float, float],
    label: str = "",
    *,
    color: str = INK_2,
    ls: str = "-",
    rad: float = 0.0,
    size: float = 6.3,
    lpos: float = 0.5,
    loff: tuple[float, float] = (0, 1.1),
    both: bool = False,
    lw: float = 1.0,
) -> None:
    ax.add_patch(
        FancyArrowPatch(
            p,
            q,
            arrowstyle="<|-|>" if both else "-|>",
            mutation_scale=8,
            color=color,
            lw=lw,
            ls=ls,
            connectionstyle=f"arc3,rad={rad}",
            shrinkA=1,
            shrinkB=1,
            zorder=1,
        )
    )
    if label:
        lx = p[0] + (q[0] - p[0]) * lpos + loff[0]
        ly = p[1] + (q[1] - p[1]) * lpos + loff[1]
        ax.text(
            lx,
            ly,
            label,
            ha="center",
            va="center",
            fontsize=size,
            color=INK,
            zorder=4,
            bbox={"fc": "white", "ec": "none", "pad": 0.4, "alpha": 0.9},
        )


def right(b: tuple[float, float, float, float], dy: float = 0) -> tuple[float, float]:
    return b[0] + b[2], b[1] + b[3] / 2 + dy


def left(b: tuple[float, float, float, float], dy: float = 0) -> tuple[float, float]:
    return b[0], b[1] + b[3] / 2 + dy


def top(b: tuple[float, float, float, float], dx: float = 0) -> tuple[float, float]:
    return b[0] + b[2] / 2 + dx, b[1] + b[3]


def bottom(b: tuple[float, float, float, float], dx: float = 0) -> tuple[float, float]:
    return b[0] + b[2] / 2 + dx, b[1]


def save(fig: plt.Figure, name: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / f"{name}.png", dpi=DPI, facecolor="white")
    plt.close(fig)
    print(f"docs/img/{name}.png")


# ----------------------------------------------------------------------------- diagramas

ROWS = ("mqtt", "coap", "http", "amqp", "ws")
ROW_Y = dict(zip(ROWS, (49, 41, 33, 25, 17), strict=True))
BH = 6.0  # altura das caixas


def diagram_architecture() -> None:
    fig, ax = canvas(4.6, ylim=64)
    panel(
        ax,
        0.6,
        0.6,
        98.8,
        62.8,
        "Docker Desktop — VM Linux (relógio único para todos os containers)"
        " · rede bridge do Compose",
        dashed=True,
    )
    panel(ax, 2, 15, 20, 43, "simuladores · imagem iotsim:dev")
    panel(ax, 35, 15, 21, 43, "servidores / brokers")
    panel(ax, 60, 15, 18, 43, "consumidores")

    devices = {
        "mqtt": "mqtt-devices\naiomqtt",
        "coap": "coap-devices\naiocoap",
        "http": "http-devices\nhttpx",
        "amqp": "amqp-devices\nqpid-proton",
        "ws": "ws-devices\nwebsockets",
    }
    servers = {
        "mqtt": "mosquitto\nMosquitto 2.0.22 (C)",
        "coap": "coap-server\naiocoap",
        "http": "http-server\nFastAPI + uvicorn",
        "amqp": "rabbitmq\nRabbitMQ 4.1.4 (Erlang)",
        "ws": "ws-server\nwebsockets",
    }
    links = {
        "mqtt": "MQTT · TCP\n1883 | 8883",
        "coap": "CoAP · UDP\n5683 | 5684 DTLS",
        "http": "HTTP POST · TCP\n8080 | 443",
        "amqp": "AMQP 1.0 · TCP\n5672 | 5671",
        "ws": "WebSocket · TCP\n8081 | 443",
    }
    box(
        ax,
        82,
        17,
        15.5,
        38,
        "ReceiveSink\n\nem cada receptor\n\nrecv_ns =\ntime.time_ns()"
        "\n\nCSV a cada 1 s\n+ InfluxDB\n(best-effort)",
        fill=NEUTRAL,
    )
    for proto in ROWS:
        y = ROW_Y[proto]
        d = box(ax, 3.5, y, 17, BH, devices[proto], COLOR[proto])
        s = box(ax, 36.5, y, 18, BH, servers[proto], COLOR[proto])
        arrow(ax, right(d), left(s), links[proto], color=COLOR[proto], lw=1.3, loff=(0, 0))
        if proto in ("mqtt", "amqp"):
            text = (
                "mqtt-consumer\nsensors/# · QoS 2"
                if proto == "mqtt"
                else "amqp-consumer\nfila iotsim.telemetry"
            )
            c = box(ax, 61.5, y, 15, BH, text, COLOR[proto], size=7)
            arrow(ax, right(s), left(c), color=COLOR[proto], lw=1.3)
            arrow(ax, right(c), (82, y + BH / 2), color=INK_2)
        else:
            arrow(ax, right(s), (82, y + BH / 2), color=INK_2)

    sent = box(
        ax,
        2,
        3,
        30,
        7.5,
        "data/<run_id>/sent_<proto>.csv\nsent_ns · ack_ns · ok · erro (volume ./data)",
        fill="white",
        size=7,
    )
    recv = box(
        ax,
        36,
        3,
        30,
        7.5,
        "data/<run_id>/recv_<proto>.csv\nsent_ns · recv_ns · bytes (volume ./data)",
        fill="white",
        size=7,
    )
    influx = box(ax, 70, 3, 12, 7.5, "influxdb\n2.7.12", fill=NEUTRAL, size=7)
    grafana = box(ax, 86, 3, 12, 7.5, "grafana\n12.2.1 · :3000", fill=NEUTRAL, size=7)
    arrow(ax, (12, 15), top(sent, -5), "dados brutos")
    arrow(ax, (86, 17), top(recv, 4), "dados brutos", rad=-0.1, lpos=0.55)
    arrow(ax, (93, 17), top(influx, 2), "pontos", lpos=0.45)
    arrow(ax, right(influx), left(grafana), "Flux", loff=(0, 1.6))
    save(fig, "arquitetura")


# Trocas de aplicação por leitura em regime (conferidas nos pcaps do E1).
# (sentido, rótulo): ">" dispositivo → servidor, "<" servidor → dispositivo.
FLOWS: list[tuple[str, str, str, list[tuple[str, str]]]] = [
    ("mqtt", "MQTT QoS 0", "TCP · sessão aberta", [(">", "PUBLISH (41 B)")]),
    ("mqtt", "MQTT QoS 1", "TCP · sessão aberta", [(">", "PUBLISH (43 B)"), ("<", "PUBACK (4 B)")]),
    (
        "coap",
        "CoAP NON",
        "UDP · sem conexão",
        [(">", "POST NON (57 B)"), ("<", "2.04 Changed NON")],
    ),
    (
        "coap",
        "CoAP CON",
        "UDP · sem conexão",
        [(">", "POST CON (57 B)"), ("<", "ACK + 2.04 (piggyback)")],
    ),
    (
        "http",
        "HTTP/1.1",
        "TCP keep-alive",
        [(">", "POST cabeçalhos (229 B)"), (">", "corpo JSON"), ("<", "204 No Content")],
    ),
    ("amqp", "AMQP pré-liquidado", "conexão+sessão+enlace", [(">", "transfer settled (≈36 B)")]),
    (
        "amqp",
        "AMQP liquidado",
        "conexão+sessão+enlace",
        [(">", "transfer (≈35 B)"), ("<", "disposition accepted")],
    ),
    ("ws", "WebSocket", "TCP após handshake HTTP", [(">", "quadro binário (6 B)")]),
]


def diagram_flows() -> None:
    cols = 4
    fig, ax = canvas(3.7, ylim=62)
    cw, rh = 100 / cols, 31
    for i, (proto, title, sub, steps) in enumerate(FLOWS):
        cx, cy = (i % cols) * cw, 62 - (i // cols + 1) * rh
        color = COLOR[proto]
        ax.add_patch(
            FancyBboxPatch(
                (cx + 0.8, cy + 0.8),
                cw - 1.6,
                rh - 1.6,
                boxstyle="round,pad=0,rounding_size=1.2",
                fc="white",
                ec=EDGE,
                lw=0.8,
                zorder=0,
            )
        )
        ax.text(
            cx + cw / 2, cy + rh - 3, title, ha="center", fontsize=8, fontweight="bold", color=color
        )
        ax.text(
            cx + cw / 2, cy + rh - 5.8, sub, ha="center", fontsize=6.3, color=INK_2, style="italic"
        )
        xd, xs = cx + 4.5, cx + cw - 4.5
        y_top, y_bot = cy + rh - 8.5, cy + 2.5
        for x, lbl in ((xd, "disp."), (xs, "serv.")):
            ax.plot([x, x], [y_bot, y_top], color=INK_2, lw=0.8, ls=(0, (2, 2)), zorder=1)
            ax.text(x, y_top + 0.6, lbl, ha="center", va="bottom", fontsize=6, color=INK_2)
        step = (y_top - y_bot - 2) / max(len(steps), 1)
        for k, (direction, label) in enumerate(steps):
            y = y_top - 2 - k * step - 1
            p, q = ((xd, y), (xs, y - 2)) if direction == ">" else ((xs, y), (xd, y - 2))
            arrow(ax, p, q, color=color if direction == ">" else INK_2, lw=1.2)
            ax.text(
                (xd + xs) / 2, y + 0.4, label, ha="center", va="bottom", fontsize=6.2, color=INK
            )
    save(fig, "fluxos_mensagens")


def diagram_bench() -> None:
    """Bancada dos experimentos: dispositivo isolado + tshark (E1 a E4) e cgroup (E5)."""
    fig, ax = canvas(3.4, ylim=50)
    # E1 a E4
    panel(ax, 1, 1, 56, 48, "E1 · E2 · E3/E4 — um dispositivo por cenário (capture.py)")
    netns = (4, 9, 30, 30)
    ax.add_patch(
        FancyBboxPatch(
            netns[:2],
            netns[2],
            netns[3],
            boxstyle="round,pad=0,rounding_size=1.2",
            fc="white",
            ec=INK_2,
            lw=0.9,
            ls="--",
            zorder=1,
        )
    )
    ax.text(
        5,
        37.6,
        "namespace de rede do dispositivo",
        fontsize=6.3,
        color=INK_2,
        style="italic",
        va="top",
    )
    dev = box(
        ax,
        6,
        24,
        26,
        9,
        "iotsim-exp-device\niotsim-device · 1 dispositivo\nIOTSIM_MAX_MESSAGES = N",
        fill="white",
        size=7,
    )
    sniff = box(
        ax,
        6,
        11,
        26,
        9,
        "iotsim-exp-sniffer\nnicolaka/netshoot · tshark 4.4.6\nfiltro: host <servidor>",
        fill=NEUTRAL,
        size=7,
    )
    srv = box(ax, 41, 24, 14, 9, "servidor\nda pilha\nCompose", fill="white", size=7)
    arrow(ax, right(dev), left(srv), "protocolo", both=True, loff=(0, 1.4))
    arrow(ax, top(sniff), bottom(dev), "eth0", loff=(3, 0))
    pcap = box(ax, 41, 11, 14, 9, "results/\n<exp>/<run>/\n*.pcap", fill="white", size=7)
    arrow(ax, right(sniff), left(pcap))
    ax.text(
        29,
        4.5,
        "E3/E4: tc netem loss {0,1,5,10}% (seed fixa)\n"
        "na saída do dispositivo e do servidor (prio + filtro u32)",
        ha="center",
        va="center",
        fontsize=6.3,
        color=INK,
    )
    # E5
    panel(ax, 60, 1, 39, 48, "E5 — escala (e5_scale.py)")
    fleet = box(
        ax, 63, 30, 15, 10, "simulador\n10 · 100 · 1000\ndispositivos", fill="white", size=7
    )
    s5 = box(ax, 82, 30, 15, 10, "servidor\n(+ consumidor\nnos brokers)", fill="white", size=7)
    arrow(ax, right(fleet), left(s5), "1 msg/s", loff=(0, 1.4))
    box(
        ax,
        63,
        13,
        34,
        10,
        "cgroup v2 de cada container\ncpu.stat usage_usec · memory.current (a cada 5 s)",
        fill=NEUTRAL,
        size=7,
    )
    arrow(ax, bottom(fleet), (70.5, 23), color=INK_2, ls="--")
    arrow(ax, bottom(s5), (89.5, 23), color=INK_2, ls="--")
    ax.text(
        80,
        6,
        "aquecimento 60 s → janela de medição 60 s\nfrotas *-devices paradas durante o E5",
        ha="center",
        va="center",
        fontsize=6.3,
        color=INK,
    )
    save(fig, "bancada")


# ----------------------------------------------------------------------------- gráficos

REPORT = ROOT / "results" / "report"
PROTO_OF = {"MQTT": "mqtt", "CoAP": "coap", "HTTP": "http", "AMQP": "amqp", "WebSocket": "ws"}


def read_csv(name: str) -> list[dict[str, str]]:
    import csv

    with (REPORT / name).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def proto_of(scenario: str) -> str:
    return PROTO_OF[scenario.split()[0]]


def _axes_style(ax: Axes) -> None:
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(INK_2)
    ax.tick_params(colors=INK_2, labelsize=7)
    ax.grid(axis="y", color="#e4e3df", lw=0.6)
    ax.set_axisbelow(True)


def chart_delivery() -> None:
    """E4: entrega por cenário e perda (só o CoAP NON fica abaixo de 100%)."""
    rows = read_csv("e3_e4.csv")
    losses = ("0%", "1%", "5%", "10%")
    fig, ax = plt.subplots(figsize=(WIDTH_IN, 2.5))
    n = len(rows)
    width = 0.8 / len(losses)
    shades = (0.0, 0.35, 0.6, 0.8)
    for j, loss in enumerate(losses):
        for i, row in enumerate(rows):
            value = float(row[f"entrega_{loss}"])
            color = COLOR[proto_of(row["cenario"])]
            x = i + (j - 1.5) * width
            ax.bar(x, value, width * 0.92, color=tint(color, shades[j]), ec=color, lw=0.6)
            if value < 100:
                ax.text(
                    x,
                    value - 1.2,
                    f"{value:.0f}",
                    ha="center",
                    va="top",
                    fontsize=6,
                    color=INK,
                    rotation=90,
                )
    ax.set_xticks(range(n), [r["cenario"] for r in rows], rotation=25, ha="right", fontsize=7)
    ax.set_ylim(80, 101.5)
    ax.set_ylabel("entrega (%)", fontsize=7.5, color=INK)
    from matplotlib.patches import Patch

    ax.legend(
        [Patch(fc=tint(INK_2, s), ec=INK_2) for s in shades],
        [f"perda {loss}" for loss in losses],
        ncol=4,
        fontsize=6.5,
        frameon=False,
        loc="lower left",
        bbox_to_anchor=(0, 1.0),
    )
    _axes_style(ax)
    fig.tight_layout()
    save(fig, "e4_entrega")


def chart_overhead_vs_q2() -> None:
    """E1: overhead de aplicação medido versus estimado no Quadro 2 da Nota 2 (bytes)."""
    rows = [r for r in read_csv("e1.csv") if r["overhead_quadro2"] != "nan"]
    fig, ax = plt.subplots(figsize=(WIDTH_IN, 2.4))
    series = (
        ("overhead_quadro2", "Quadro 2 (Nota 2, estimado)", 0.75, ""),
        ("overhead_app", "medido sem TLS", 0.0, ""),
        ("overhead_app_tls", "medido com TLS/DTLS", 0.45, "///"),
    )
    width = 0.26
    for j, (key, _label, shade, hatch) in enumerate(series):
        for i, row in enumerate(rows):
            color = COLOR[proto_of(row["cenario"])]
            value = float(row[key])
            x = i + (j - 1) * width
            ax.bar(x, value, width * 0.92, color=tint(color, shade), ec=color, lw=0.7, hatch=hatch)
            ax.text(x, value + 4, f"{value:.0f}", ha="center", va="bottom", fontsize=6, color=INK)
    ax.set_xticks(range(len(rows)), [r["cenario"] for r in rows], fontsize=7.5)
    ax.set_ylabel(
        "bytes de protocolo por mensagem\n(acima de TCP/UDP, sem a carga útil)",
        fontsize=7,
        color=INK,
    )
    from matplotlib.patches import Patch

    ax.legend(
        [Patch(fc=tint(INK_2, s), ec=INK_2, hatch=h) for _, _, s, h in series],
        [lbl for _, lbl, _, _ in series],
        fontsize=6.5,
        frameon=False,
        ncol=3,
        loc="lower left",
        bbox_to_anchor=(0, 1.0),
    )
    ax.set_ylim(0, 310)
    _axes_style(ax)
    fig.tight_layout()
    save(fig, "e1_overhead_vs_quadro2")


def main() -> None:
    plt.rcParams.update({"font.family": "sans-serif", "font.size": 8})
    diagram_architecture()
    diagram_flows()
    diagram_bench()
    chart_delivery()
    chart_overhead_vs_q2()


if __name__ == "__main__":
    main()
