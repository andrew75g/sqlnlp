import base64
import io

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

_CHART_KINDS = {"bar", "line"}


def render_chart(
    chart_type: str,
    title: str,
    x_label: str,
    y_label: str,
    labels: list[str],
    values: list[float],
) -> str:
    """Render a bar or line chart and return it as a base64-encoded PNG."""
    if chart_type not in _CHART_KINDS:
        raise ValueError(f"Unsupported chart_type: {chart_type!r}")

    fig, ax = plt.subplots(figsize=(8, 5))
    if chart_type == "bar":
        ax.bar(labels, values)
    else:
        ax.plot(labels, values, marker="o")

    ax.set_title(title)
    ax.set_xlabel(x_label)
    ax.set_ylabel(y_label)
    plt.setp(ax.get_xticklabels(), rotation=45, ha="right")
    fig.tight_layout()

    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150)
    plt.close(fig)
    buf.seek(0)
    return base64.b64encode(buf.read()).decode("ascii")
