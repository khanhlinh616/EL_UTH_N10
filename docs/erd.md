# Entity-Relationship Diagram (CargoLens)

```mermaid
erDiagram
    sets ||--o{ docs : contains
    sets ||--o{ runs : executes
    sets ||--o{ issues : has
    runs ||--o{ fields : produces
    runs ||--o{ items : produces
    runs ||--o{ issues : detects
    docs ||--o{ fields : owns
    docs ||--o{ items : owns
    docs ||--o{ issues : references

    sets {
        int id PK
        string name
        string status "new|running|review|confirmed|rejected|error"
        string note
        string err_step
        string err_msg
        datetime created_at
        datetime updated_at
        datetime confirmed_at
    }

    docs {
        int id PK
        int set_id FK
        string doc_type "invoice|packing_list|bill_of_lading"
        string orig_name
        string file_path
        string mime_type
        string file_hash
        int page_count
        json page_sizes_json
        string ocr_engine
        json ocr_json
        float ocr_ms
        string status
        string err_msg
        datetime created_at
    }

    runs {
        int id PK
        int set_id FK
        string method "A|B|C"
        string ocr_engine "tesseract|paddle"
        json config_json
        string device
        float ocr_ms
        float ext_ms
        float val_ms
        float total_ms
        string status "running|done|error"
        string err_step
        string err_msg
        datetime created_at
    }

    fields {
        int id PK
        int run_id FK
        int doc_id FK
        string key
        string val_model "immutable model output"
        string val_cur "current or manually edited value"
        string raw_text
        string unit
        float conf
        json bbox_json
        int page
        string source "model|manual"
        bool is_norm_ok
        datetime created_at
        datetime updated_at
    }

    items {
        int id PK
        int run_id FK
        int doc_id FK
        int row_idx
        json data_model_json "immutable model output"
        json data_cur_json "current or manually edited row"
        string source "model|manual"
        datetime created_at
        datetime updated_at
    }

    issues {
        int id PK
        int set_id FK
        int run_id FK
        string code "UPPER_SNAKE rule code"
        string severity "error|warning"
        int doc_id FK
        int doc2_id FK
        string field_key
        int row_idx
        string val_left
        string val_right
        string message
        string status "open|resolved"
        datetime created_at
    }

    evals {
        int id PK
        string method "A|B|C"
        string ocr_engine
        string split "val|test|test_seen|test_unseen"
        json config_json
        json hw_json
        float f1
        float precision
        float recall
        float err_det_rate
        float false_alarm_rate
        float avg_ms
        float med_ms
        float min_ms
        float max_ms
        json details_json
        string status "done|not_run"
        string note
        datetime created_at
    }
```
