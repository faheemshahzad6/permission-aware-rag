# Third-party notices

This repository's own code is under the MIT licence (see `LICENSE`). It uses the following third-party software, models and data, each under its own licence. Nothing from them is copied into this repository; models and data are downloaded when the scripts run.

## Data

- SciFact, by David Wadden, Shanchuan Lin, Kyle Lo, Lucy Lu Wang, Madeleine van Zuylen, Arman Cohan and Hannaneh Hajishirzi (Allen Institute for AI), 2020. https://github.com/allenai/scifact. Claims and labels under CC BY 4.0, abstracts under ODC-By 1.0, as stated in the repository's LICENSE.md. Used through the BEIR copies on Hugging Face: https://huggingface.co/datasets/BeIR/scifact and https://huggingface.co/datasets/BeIR/scifact-qrels.
- The company, its users, groups, folders and access rights are invented by `src/permission_aware_rag/access.py` with a fixed seed. They describe no real organisation.

## Models

- BAAI/bge-m3, revision 5617a9f61b028005a4858fdac845db406aefb181, MIT licence. https://huggingface.co/BAAI/bge-m3
- mlx-community/Qwen3-4B-Instruct-2507-4bit, revision 50d427756c6b1b2fe0c0a10f67fbda1fc8e82c1b, a 4-bit conversion of Qwen/Qwen3-4B-Instruct-2507, Apache-2.0 licence. https://huggingface.co/mlx-community/Qwen3-4B-Instruct-2507-4bit and https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507

## Software

- PostgreSQL, PostgreSQL License. https://www.postgresql.org
- pgvector, the PostgreSQL extension, PostgreSQL License. https://github.com/pgvector/pgvector. Run through the pgvector/pgvector Docker image.
- pgvector-python, MIT. https://github.com/pgvector/pgvector-python
- psycopg, LGPL-3.0, used as an installed library without modification. https://github.com/psycopg/psycopg
- sentence-transformers, Apache-2.0. https://github.com/huggingface/sentence-transformers
- PyTorch, BSD-3-Clause. https://github.com/pytorch/pytorch
- Hugging Face datasets, Apache-2.0. https://github.com/huggingface/datasets
- mlx-lm, MIT. https://github.com/ml-explore/mlx-lm
- NumPy, BSD-3-Clause. https://github.com/numpy/numpy
