"""Traducción de un modelo NeuroLang validado a una definición de PyTorch."""
import keyword
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .compiler import Model


def generate_python(model: "Model") -> str:
    name = model.name
    if keyword.iskeyword(name) or name in {"__debug__", "nn"}:
        name += "_"
    lines = ["import torch.nn as nn", "", f"{name} = nn.Sequential("]
    for layer in model.layers:
        lines.append(f"    nn.Linear({layer.weight_rows}, {layer.units}, bias=False),")
    lines.append(")")
    return "\n".join(lines) + "\n"
