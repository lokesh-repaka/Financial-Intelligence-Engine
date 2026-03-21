import torch
import torch.nn as nn

class LSTMForecasterModel(nn.Module):
    def __init__(self, input_dim: int = 3, hidden_dim: int = 64, num_layers: int = 2):
        super(LSTMForecasterModel, self).__init__()
        
        # LSTM layer
        # batch_first=True means input shape is (batch, seq_len, input_dim)
        self.lstm = nn.LSTM(
            input_size=input_dim,
            hidden_size=hidden_dim,
            num_layers=num_layers,
            batch_first=True,
            dropout=0.2 if num_layers > 1 else 0
        )
        
        # Dense layer for final prediction
        self.fc = nn.Sequential(
            nn.Linear(hidden_dim, 32),
            nn.ReLU(),
            nn.Linear(32, 1) # Predict single value: amount
        )

    def forward(self, x):
        # x shape: (batch, seq_len, input_dim)
        
        # LSTM output: (batch, seq_len, hidden_dim)
        # We only need the last step's output for prediction
        lstm_out, (h_n, c_n) = self.lstm(x)
        
        # Get last sequence step
        last_step = lstm_out[:, -1, :]
        
        # Predict amount
        prediction = self.fc(last_step)
        return prediction
