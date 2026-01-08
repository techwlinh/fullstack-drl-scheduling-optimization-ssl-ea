import math

import torch
import torch.nn as nn

from src.models.normalizer import Normalizer
from src.models.position import PositionalEncoding


class SecondNet(nn.Module):
    def __init__(self, input_dim: int):
        super(SecondNet, self).__init__()

        self.first_attention_head = nn.MultiheadAttention(
            embed_dim=input_dim,
            num_heads=2,
            bias=False,
            add_bias_kv=False,
            batch_first=True,
        )
        self.alpha = nn.Parameter(
            data=torch.full(size=(1,), fill_value=1.0, dtype=torch.float)
        )
        self.beta = nn.Parameter(
            data=torch.full(size=(1,), fill_value=1.0, dtype=torch.float)
        )
        self.linear = nn.Sequential(
            init_weights(m=nn.Linear(in_features=input_dim, out_features=16)),
            nn.Tanh(),
            init_weights(m=nn.Linear(in_features=16, out_features=16)),
            nn.Tanh(),
            init_weights(
                m=nn.Linear(in_features=16, out_features=1, bias=False), std=0.01
            ),
        )

    def forward(self, x):
        x_init: torch.Tensor = self.alpha * x
        x = x_init.unsqueeze(0)
        x, _ = self.first_attention_head.forward(x, x, x, need_weights=False)
        x = x.squeeze(0)
        x = x_init + (self.beta * x)
        return self.linear(x)


class Network(nn.Module):
    def __init__(
        self,
        input_dim: int,
        embedding_len: int,
        normalizer_state_dict_path: str,
        embedding_state_dict_path: str,
    ):
        super(Network, self).__init__()
        self.normalizer = Normalizer(input_dim)
        self.normalizer.load_state_dict(torch.load(normalizer_state_dict_path))

        self.embedding = PositionalEncoding(embedding_len, input_dim)
        self.embedding.load_state_dict(torch.load(embedding_state_dict_path))
        
        self.inner_net = SecondNet(input_dim)

    def forward(self, x_init: torch.Tensor, i: int):
        x_init = self.normalizer(x_init)
        x = self.embedding(x_init, i)
        return self.inner_net(x)


def init_weights(m: nn.Linear, std=math.sqrt(2)):
    torch.nn.init.orthogonal_(m.weight, gain=std)
    if m.bias is not None:
        torch.nn.init.constant_(m.bias, 0)
    return m
