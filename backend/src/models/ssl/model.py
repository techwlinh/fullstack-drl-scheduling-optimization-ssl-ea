import math

import torch
import torch.nn as nn

from src.models.position import PositionalEncoding


class SelfSupervision(nn.Module):
    def __init__(self, input_dim: int, embedding_len: int):
        super(SelfSupervision, self).__init__()

        self.embedding = PositionalEncoding(embedding_len, input_dim)
        self.attention_head = nn.MultiheadAttention(
            embed_dim=input_dim,
            num_heads=2,
            bias=False,
            add_bias_kv=False,
            batch_first=True,
        )
        self.output = nn.Linear(input_dim, embedding_len, bias=False)
        torch.nn.init.xavier_normal_(self.output.weight)
        
    def forward(self, x, i):
        x: torch.Tensor = self.embedding(x, i)
        x = x.unsqueeze(0)
        x, _ = self.attention_head.forward(x, x, x, need_weights=False)
        x = x.squeeze(0)
        return self.output(x)



