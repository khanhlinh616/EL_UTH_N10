# Huấn luyện LayoutLMv3 (Phương pháp B)

## Quy trình Colab (FR-20)
1. Clone nhánh `p8-train` trên Google Colab (GPU).
2. Sinh dữ liệu cùng seed (không upload dữ liệu lên GitHub):
   ```bash
   python scripts/gen.py --out data/synth --num-sets 60 --seed 42 --noise light
   ```
3. Huấn luyện chỉ trên `train` và `val`:
   ```bash
   python scripts/train_b.py --data-dir data/synth --out-dir data/ckpt/layoutlmv3 --log-path logs/b_train.json --epochs 5 --seed 42
   ```
4. Lưu checkpoint (`data/ckpt/layoutlmv3/best`) lên Google Drive và commit duy nhất `logs/b_train.json` lên nhánh `p8-train`.

## Trạng thái checkpoint
- **Trạng thái**: Chưa chạy huấn luyện trên Colab.
- **Link Drive**: (chưa có)
- **SHA256**: (chưa có)
