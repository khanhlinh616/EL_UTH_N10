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
- **Trạng thái**: Đã huấn luyện thực tế 5 epochs (`batch_size=2`, `lr=5e-5`, `seed=42`, `fp16=True`) trên GPU `NVIDIA GeForce RTX 3050 6GB Laptop GPU` (`train_time_sec=71.59s`, `eval_loss=0.0294`, `eval_f1=0.9970` tại epoch 4–5). Log lưu tại `logs/b_train.json`, checkpoint lưu cục bộ tại `data/ckpt/layoutlmv3/best`.
- **Link Drive**: (chưa tải lên Drive; chạy suy luận trực tiếp từ checkpoint cục bộ)
- **SHA256**: `ad43e64397d4f7e73ddf374c9c9d2e0c8f0036793c540b301b8762c327d2e73c`
