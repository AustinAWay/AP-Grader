"""
Download all scored sample response PDFs from College Board for 8 AP subjects.
URLs sourced from the scoring rubric index DOCX files.
Only downloads Scored Sample Response PDFs (the -apc- files).
"""

import subprocess
import os
import sys
import time

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DOWNLOADS = {
    "apush": [
        ("2021_saq1", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-us-history-saq1.pdf"),
        ("2021_saq2", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-us-history-saq2.pdf"),
        ("2021_saq3", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-us-history-saq3.pdf"),
        ("2021_saq4", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-us-history-saq4.pdf"),
        ("2021_dbq", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-us-history-dbq.pdf"),
        ("2021_leq2", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-us-history-leq2.pdf"),
        ("2021_leq3", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-us-history-leq3.pdf"),
        ("2021_leq4", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-us-history-leq4.pdf"),
        ("2022_saq1", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-us-history-saq1.pdf"),
        ("2022_saq2", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-us-history-saq2.pdf"),
        ("2022_saq3", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-us-history-saq3.pdf"),
        ("2022_saq4", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-us-history-saq4.pdf"),
        ("2022_dbq", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-us-history-dbq.pdf"),
        ("2022_leq2", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-us-history-leq2.pdf"),
        ("2022_leq3", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-us-history-leq3.pdf"),
        ("2022_leq4", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-us-history-leq4.pdf"),
        ("2023_set1_saq1", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-us-history-saq1-set-1.pdf"),
        ("2023_set1_saq2", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-us-history-saq2-set-1.pdf"),
        ("2023_set1_saq3", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-us-history-saq3-set-1.pdf"),
        ("2023_set1_saq4", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-us-history-saq4-set-1.pdf"),
        ("2023_set1_dbq", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-us-history-dbq-set-1.pdf"),
        ("2023_set1_leq2", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-us-history-leq2-set-1.pdf"),
        ("2023_set1_leq3", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-us-history-leq3-set-1.pdf"),
        ("2023_set1_leq4", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-us-history-leq4-set-1.pdf"),
        ("2023_set2_saq1", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-us-history-saq1-set-2.pdf"),
        ("2023_set2_saq2", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-us-history-saq2-set-2.pdf"),
        ("2023_set2_saq3", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-us-history-saq3-set-2.pdf"),
        ("2023_set2_saq4", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-us-history-saq4-set-2.pdf"),
        ("2023_set2_dbq", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-us-history-dbq-set-2.pdf"),
        ("2023_set2_leq2", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-us-history-leq2-set-2.pdf"),
        ("2023_set2_leq3", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-us-history-leq3-set-2.pdf"),
        ("2023_set2_leq4", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-us-history-leq4-set-2.pdf"),
        ("2024_set1_saq1", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-us-history-saq1-set-1.pdf"),
        ("2024_set1_saq2", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-us-history-saq2-set-1.pdf"),
        ("2024_set1_saq3", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-us-history-saq3-set-1.pdf"),
        ("2024_set1_saq4", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-us-history-saq4-set-1.pdf"),
        ("2024_set1_dbq", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-us-history-dbq-set-1.pdf"),
        ("2024_set1_leq2", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-us-history-leq2-set-1.pdf"),
        ("2024_set1_leq3", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-us-history-leq3-set-1.pdf"),
        ("2024_set1_leq4", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-us-history-leq4-set-1.pdf"),
        ("2024_set2_saq1", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-us-history-saq1-set-2.pdf"),
        ("2024_set2_saq2", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-us-history-saq2-set-2.pdf"),
        ("2024_set2_saq3", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-us-history-saq3-set-2.pdf"),
        ("2024_set2_saq4", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-us-history-saq4-set-2.pdf"),
        ("2024_set2_dbq", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-us-history-dbq-set-2.pdf"),
        ("2024_set2_leq2", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-us-history-leq2-set-2.pdf"),
        ("2024_set2_leq3", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-us-history-leq3-set-2.pdf"),
        ("2024_set2_leq4", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-us-history-leq4-set-2.pdf"),
        ("2025_set1_saq1", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-us-history-saq1-set-1.pdf"),
        ("2025_set1_saq2", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-us-history-saq2-set-1.pdf"),
        ("2025_set1_saq3", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-us-history-saq3-set-1.pdf"),
        ("2025_set1_saq4", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-us-history-saq4-set-1.pdf"),
        ("2025_set1_dbq", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-us-history-dbq-set-1.pdf"),
        ("2025_set1_leq2", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-us-history-leq2-set-1.pdf"),
        ("2025_set1_leq3", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-us-history-leq3-set-1.pdf"),
        ("2025_set1_leq4", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-us-history-leq4-set-1.pdf"),
        ("2025_set2_saq1", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-us-history-saq1-set-2.pdf"),
        ("2025_set2_saq2", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-us-history-saq2-set-2.pdf"),
        ("2025_set2_saq3", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-us-history-saq3-set-2.pdf"),
        ("2025_set2_saq4", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-us-history-saq4-set-2.pdf"),
        ("2025_set2_dbq", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-us-history-dbq-set-2.pdf"),
        ("2025_set2_leq2", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-us-history-leq2-set-2.pdf"),
        ("2025_set2_leq3", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-us-history-leq3-set-2.pdf"),
        ("2025_set2_leq4", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-us-history-leq4-set-2.pdf"),
    ],

    "apwh": [
        ("2021_saq1", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-world-history-saq1.pdf"),
        ("2021_saq2", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-world-history-saq2.pdf"),
        ("2021_saq3", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-world-history-saq3.pdf"),
        ("2021_saq4", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-world-history-saq4.pdf"),
        ("2021_dbq", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-world-history-dbq.pdf"),
        ("2021_leq2", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-world-history-leq2.pdf"),
        ("2021_leq3", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-world-history-leq3.pdf"),
        ("2021_leq4", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-world-history-leq4.pdf"),
        ("2022_saq1", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-world-history-modern-saq1.pdf"),
        ("2022_saq2", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-world-history-modern-saq2.pdf"),
        ("2022_saq3", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-world-history-modern-saq3.pdf"),
        ("2022_saq4", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-world-history-modern-saq4.pdf"),
        ("2022_dbq", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-world-history-modern-dbq.pdf"),
        ("2022_leq2", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-world-history-modern-leq2.pdf"),
        ("2022_leq3", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-world-history-modern-leq3.pdf"),
        ("2022_leq4", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-world-history-modern-leq4.pdf"),
        ("2023_set1_saq1", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-world-history-modern-saq1-set-1.pdf"),
        ("2023_set1_saq2", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-world-history-modern-saq2-set-1.pdf"),
        ("2023_set1_saq3", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-world-history-modern-saq3-set-1.pdf"),
        ("2023_set1_saq4", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-world-history-modern-saq4-set-1.pdf"),
        ("2023_set1_dbq", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-world-history-modern-dbq-set-1.pdf"),
        ("2023_set1_leq2", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-world-history-modern-leq2-set-1.pdf"),
        ("2023_set1_leq3", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-world-history-modern-leq3-set-1.pdf"),
        ("2023_set1_leq4", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-world-history-modern-leq4-set-1.pdf"),
        ("2023_set2_saq1", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-world-history-modern-saq1-set-2.pdf"),
        ("2023_set2_saq2", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-world-history-modern-saq2-set-2.pdf"),
        ("2023_set2_saq3", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-world-history-modern-saq3-set-2.pdf"),
        ("2023_set2_saq4", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-world-history-modern-saq4-set-2.pdf"),
        ("2023_set2_dbq", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-world-history-modern-dbq-set-2.pdf"),
        ("2023_set2_leq2", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-world-history-modern-leq2-set-2.pdf"),
        ("2023_set2_leq3", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-world-history-modern-leq3-set-2.pdf"),
        ("2023_set2_leq4", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-world-history-modern-leq4-set-2.pdf"),
        ("2024_set1_saq1", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-world-history-saq1-set-1.pdf"),
        ("2024_set1_saq2", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-world-history-saq2-set-1.pdf"),
        ("2024_set1_saq3", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-world-history-saq3-set-1.pdf"),
        ("2024_set1_saq4", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-world-history-saq4-set-1.pdf"),
        ("2024_set1_dbq", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-world-history-dbq-set-1.pdf"),
        ("2024_set1_leq2", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-world-history-leq2-set-1.pdf"),
        ("2024_set1_leq3", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-world-history-leq3-set-1.pdf"),
        ("2024_set1_leq4", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-world-history-leq4-set-1.pdf"),
        ("2024_set2_saq1", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-world-history-saq1-set-2.pdf"),
        ("2024_set2_saq2", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-world-history-saq2-set-2.pdf"),
        ("2024_set2_saq3", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-world-history-saq3-set-2.pdf"),
        ("2024_set2_saq4", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-world-history-saq4-set-2.pdf"),
        ("2024_set2_dbq", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-world-history-dbq-set-2.pdf"),
        ("2024_set2_leq2", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-world-history-leq2-set-2.pdf"),
        ("2024_set2_leq3", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-world-history-leq3-set-2.pdf"),
        ("2024_set2_leq4", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-world-history-leq4-set-2.pdf"),
        ("2025_set1_saq1", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-world-history-saq1-set-1.pdf"),
        ("2025_set1_saq2", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-world-history-saq2-set-1.pdf"),
        ("2025_set1_saq3", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-world-history-saq3-set-1.pdf"),
        ("2025_set1_saq4", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-world-history-saq4-set-1.pdf"),
        ("2025_set1_dbq", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-world-history-dbq-set-1.pdf"),
        ("2025_set1_leq2", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-world-history-leq2-set-1.pdf"),
        ("2025_set1_leq3", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-world-history-leq3-set-1.pdf"),
        ("2025_set1_leq4", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-world-history-leq4-set-1.pdf"),
        ("2025_set2_saq1", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-world-history-saq1-set-2.pdf"),
        ("2025_set2_saq2", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-world-history-saq2-set-2.pdf"),
        ("2025_set2_saq3", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-world-history-saq3-set-2.pdf"),
        ("2025_set2_saq4", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-world-history-saq4-set-2.pdf"),
        ("2025_set2_dbq", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-world-history-dbq-set-2.pdf"),
        ("2025_set2_leq2", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-world-history-leq2-set-2.pdf"),
        ("2025_set2_leq3", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-world-history-leq3-set-2.pdf"),
        ("2025_set2_leq4", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-world-history-leq4-set-2.pdf"),
    ],

    "ap_euro": [
        ("2021_saq1", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-european-history-saq1.pdf"),
        ("2021_saq2", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-european-history-saq2.pdf"),
        ("2021_saq3", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-european-history-saq3.pdf"),
        ("2021_saq4", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-european-history-saq4.pdf"),
        ("2021_dbq", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-european-history-dbq.pdf"),
        ("2021_leq2", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-european-history-leq2.pdf"),
        ("2021_leq3", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-european-history-leq3.pdf"),
        ("2021_leq4", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-european-history-leq4.pdf"),
        ("2022_saq1", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-european-history-saq1.pdf"),
        ("2022_saq2", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-european-history-saq2.pdf"),
        ("2022_saq3", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-european-history-saq3.pdf"),
        ("2022_saq4", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-european-history-saq4.pdf"),
        ("2022_dbq", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-european-history-dbq.pdf"),
        ("2022_leq2", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-european-history-leq2.pdf"),
        ("2022_leq3", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-european-history-leq3.pdf"),
        ("2022_leq4", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-european-history-leq4.pdf"),
        ("2023_set1_saq1", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-european-history-saq1-set-1.pdf"),
        ("2023_set1_saq2", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-european-history-saq2-set-1.pdf"),
        ("2023_set1_saq3", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-european-history-saq3-set-1.pdf"),
        ("2023_set1_saq4", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-european-history-saq4-set-1.pdf"),
        ("2023_set1_dbq", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-european-history-dbq-set-1.pdf"),
        ("2023_set1_leq2", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-european-history-leq2-set-1.pdf"),
        ("2023_set1_leq3", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-european-history-leq3-set-1.pdf"),
        ("2023_set1_leq4", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-european-history-leq4-set-1.pdf"),
        ("2023_set2_saq1", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-european-history-saq1-set-2.pdf"),
        ("2023_set2_saq2", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-european-history-saq2-set-2.pdf"),
        ("2023_set2_saq3", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-european-history-saq3-set-2.pdf"),
        ("2023_set2_saq4", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-european-history-saq4-set-2.pdf"),
        ("2023_set2_dbq", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-european-history-dbq-set-2.pdf"),
        ("2023_set2_leq2", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-european-history-leq2-set-2.pdf"),
        ("2023_set2_leq3", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-european-history-leq3-set-2.pdf"),
        ("2023_set2_leq4", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-european-history-leq4-set-2.pdf"),
        ("2024_set1_saq1", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-european-history-saq1-set-1.pdf"),
        ("2024_set1_saq2", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-european-history-saq2-set-1.pdf"),
        ("2024_set1_saq3", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-european-history-saq3-set-1.pdf"),
        ("2024_set1_saq4", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-european-history-saq4-set-1.pdf"),
        ("2024_set1_dbq", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-european-history-dbq-set-1.pdf"),
        ("2024_set1_leq2", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-european-history-leq2-set-1.pdf"),
        ("2024_set1_leq3", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-european-history-leq3-set-1.pdf"),
        ("2024_set1_leq4", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-european-history-leq4-set-1.pdf"),
        ("2024_set2_saq1", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-european-history-saq1-set-2.pdf"),
        ("2024_set2_saq2", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-european-history-saq2-set-2.pdf"),
        ("2024_set2_saq3", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-european-history-saq3-set-2.pdf"),
        ("2024_set2_saq4", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-european-history-saq4-set-2.pdf"),
        ("2024_set2_dbq", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-european-history-dbq-set-2.pdf"),
        ("2024_set2_leq2", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-european-history-leq2-set-2.pdf"),
        ("2024_set2_leq3", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-european-history-leq3-set-2.pdf"),
        ("2024_set2_leq4", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-european-history-leq4-set-2.pdf"),
        ("2025_set1_saq1", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-european-history-saq1-set-1.pdf"),
        ("2025_set1_saq2", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-european-history-saq2-set-1.pdf"),
        ("2025_set1_saq3", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-european-history-saq3-set-1.pdf"),
        ("2025_set1_saq4", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-european-history-saq4-set-1.pdf"),
        ("2025_set1_dbq", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-european-history-dbq-set-1.pdf"),
        ("2025_set1_leq2", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-european-history-leq2-set-1.pdf"),
        ("2025_set1_leq3", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-european-history-leq3-set-1.pdf"),
        ("2025_set1_leq4", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-european-history-leq4-set-1.pdf"),
        ("2025_set2_saq1", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-european-history-saq1-set-2.pdf"),
        ("2025_set2_saq2", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-european-history-saq2-set-2.pdf"),
        ("2025_set2_saq3", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-european-history-saq3-set-2.pdf"),
        ("2025_set2_saq4", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-european-history-saq4-set-2.pdf"),
        ("2025_set2_dbq", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-european-history-dbq-set-2.pdf"),
        ("2025_set2_leq2", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-european-history-leq2-set-2.pdf"),
        ("2025_set2_leq3", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-european-history-leq3-set-2.pdf"),
        ("2025_set2_leq4", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-european-history-leq4-set-2.pdf"),
    ],

    "ap_us_gov": [
        ("2021_set1_q1", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-us-go-po-q1-set-1.pdf"),
        ("2021_set1_q2", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-us-go-po-q2-set-1.pdf"),
        ("2021_set1_q3", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-us-go-po-q3-set-1.pdf"),
        ("2021_set1_q4", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-us-go-po-q4-set-1.pdf"),
        ("2021_set2_q1", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-us-go-po-q1-set-2.pdf"),
        ("2021_set2_q2", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-us-go-po-q2-set-2.pdf"),
        ("2021_set2_q3", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-us-go-po-q3-set-2.pdf"),
        ("2021_set2_q4", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-us-go-po-q4-set-2.pdf"),
        ("2022_set1_q1", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-us-go-po-q1-set-1.pdf"),
        ("2022_set1_q2", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-us-go-po-q2-set-1.pdf"),
        ("2022_set1_q3", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-us-go-po-q3-set-1.pdf"),
        ("2022_set1_q4", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-us-go-po-q4-set-1.pdf"),
        ("2022_set2_q1", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-us-go-po-q1-set-2.pdf"),
        ("2022_set2_q2", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-us-go-po-q2-set-2.pdf"),
        ("2022_set2_q3", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-us-go-po-q3-set-2.pdf"),
        ("2022_set2_q4", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-us-go-po-q4-set-2.pdf"),
        ("2023_set1_q1", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-us-go-po-q1-set-1.pdf"),
        ("2023_set1_q2", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-us-go-po-q2-set-1.pdf"),
        ("2023_set1_q3", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-us-go-po-q3-set-1.pdf"),
        ("2023_set1_q4", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-us-go-po-q4-set-1.pdf"),
        ("2023_set2_q1", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-us-go-po-q1-set-2.pdf"),
        ("2023_set2_q2", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-us-go-po-q2-set-2.pdf"),
        ("2023_set2_q3", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-us-go-po-q3-set-2.pdf"),
        ("2023_set2_q4", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-us-go-po-q4-set-2.pdf"),
        ("2024_set1_q1", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-us-go-po-q1-set-1.pdf"),
        ("2024_set1_q2", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-us-go-po-q2-set-1.pdf"),
        ("2024_set1_q3", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-us-go-po-q3-set-1.pdf"),
        ("2024_set1_q4", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-us-go-po-q4-set-1.pdf"),
        ("2024_set2_q1", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-us-go-po-q1-set-2.pdf"),
        ("2024_set2_q2", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-us-go-po-q2-set-2.pdf"),
        ("2024_set2_q3", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-us-go-po-q3-set-2.pdf"),
        ("2024_set2_q4", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-us-go-po-q4-set-2.pdf"),
        ("2025_set1_q1", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-us-go-po-q1-set-1.pdf"),
        ("2025_set1_q2", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-us-go-po-q2-set-1.pdf"),
        ("2025_set1_q3", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-us-go-po-q3-set-1.pdf"),
        ("2025_set1_q4", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-us-go-po-q4-set-1.pdf"),
        ("2025_set2_q1", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-us-go-po-q1-set-2.pdf"),
        ("2025_set2_q2", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-us-go-po-q2-set-2.pdf"),
        ("2025_set2_q3", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-us-go-po-q3-set-2.pdf"),
        ("2025_set2_q4", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-us-go-po-q4-set-2.pdf"),
    ],

    "ap_comp_gov": [
        ("2021_set1_q1", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-comp-go-po-q1-set-1.pdf"),
        ("2021_set1_q2", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-comp-go-po-q2-set-1.pdf"),
        ("2021_set1_q3", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-comp-go-po-q3-set-1.pdf"),
        ("2021_set1_q4", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-comp-go-po-q4-set-1.pdf"),
        ("2021_set2_q1", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-comp-go-po-q1-set-2.pdf"),
        ("2021_set2_q2", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-comp-go-po-q2-set-2.pdf"),
        ("2021_set2_q3", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-comp-go-po-q3-set-2.pdf"),
        ("2021_set2_q4", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-comp-go-po-q4-set-2.pdf"),
        ("2022_set1_q1", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-comp-go-po-q1-set-1.pdf"),
        ("2022_set1_q2", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-comp-go-po-q2-set-1.pdf"),
        ("2022_set1_q3", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-comp-go-po-q3-set-1.pdf"),
        ("2022_set1_q4", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-comp-go-po-q4-set-1.pdf"),
        ("2022_set2_q1", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-comp-go-po-q1-set-2.pdf"),
        ("2022_set2_q2", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-comp-go-po-q2-set-2.pdf"),
        ("2022_set2_q3", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-comp-go-po-q3-set-2.pdf"),
        ("2022_set2_q4", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-comp-go-po-q4-set-2.pdf"),
        ("2023_set1_q1", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-comp-go-po-q1-set-1.pdf"),
        ("2023_set1_q2", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-comp-go-po-q2-set-1.pdf"),
        ("2023_set1_q3", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-comp-go-po-q3-set-1.pdf"),
        ("2023_set1_q4", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-comp-go-po-q4-set-1.pdf"),
        ("2023_set2_q1", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-comp-go-po-q1-set-2.pdf"),
        ("2023_set2_q2", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-comp-go-po-q2-set-2.pdf"),
        ("2023_set2_q3", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-comp-go-po-q3-set-2.pdf"),
        ("2023_set2_q4", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-comp-go-po-q4-set-2.pdf"),
        ("2024_set1_q1", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-comp-go-po-q1-set-1.pdf"),
        ("2024_set1_q2", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-comp-go-po-q2-set-1.pdf"),
        ("2024_set1_q3", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-comp-go-po-q3-set-1.pdf"),
        ("2024_set1_q4", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-comp-go-po-q4-set-1.pdf"),
        ("2024_set2_q1", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-comp-go-po-q1-set-2.pdf"),
        ("2024_set2_q2", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-comp-go-po-q2-set-2.pdf"),
        ("2024_set2_q3", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-comp-go-po-q3-set-2.pdf"),
        ("2024_set2_q4", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-comp-go-po-q4-set-2.pdf"),
        ("2025_set1_q1", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-comp-go-po-q1-set-1.pdf"),
        ("2025_set1_q2", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-comp-go-po-q2-set-1.pdf"),
        ("2025_set1_q3", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-comp-go-po-q3-set-1.pdf"),
        ("2025_set1_q4", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-comp-go-po-q4-set-1.pdf"),
        ("2025_set2_q1", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-comp-go-po-q1-set-2.pdf"),
        ("2025_set2_q2", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-comp-go-po-q2-set-2.pdf"),
        ("2025_set2_q3", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-comp-go-po-q3-set-2.pdf"),
        ("2025_set2_q4", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-comp-go-po-q4-set-2.pdf"),
    ],

    "ap_english_lang": [
        ("2021_q1", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-english-language-q1.pdf"),
        ("2021_q2", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-english-language-q2.pdf"),
        ("2021_q3", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-english-language-q3.pdf"),
        ("2022_q1", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-english-language-q1.pdf"),
        ("2022_q2", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-english-language-q2.pdf"),
        ("2022_q3", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-english-language-q3.pdf"),
        ("2023_set1_q1", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-english-language-q1-set-1.pdf"),
        ("2023_set1_q2", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-english-language-q2-set-1.pdf"),
        ("2023_set1_q3", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-english-language-q3-set-1.pdf"),
        ("2023_set2_q1", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-english-language-q1-set-2.pdf"),
        ("2023_set2_q2", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-english-language-q2-set-2.pdf"),
        ("2023_set2_q3", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-english-language-q3-set-2.pdf"),
        ("2024_set1_q1", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-english-language-q1-set-1.pdf"),
        ("2024_set1_q2", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-english-language-q2-set-1.pdf"),
        ("2024_set1_q3", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-english-language-q3-set-1.pdf"),
        ("2024_set2_q1", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-english-language-q1-set-2.pdf"),
        ("2024_set2_q2", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-english-language-q2-set-2.pdf"),
        ("2024_set2_q3", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-english-language-q3-set-2.pdf"),
        ("2025_set1_q1", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-english-language-q1-set-1.pdf"),
        ("2025_set1_q2", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-english-language-q2-set-1.pdf"),
        ("2025_set1_q3", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-english-language-q3-set-1.pdf"),
        ("2025_set2_q1", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-english-language-q1-set-2.pdf"),
        ("2025_set2_q2", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-english-language-q2-set-2.pdf"),
        ("2025_set2_q3", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-english-language-q3-set-2.pdf"),
    ],

    "ap_english_lit": [
        ("2021_q1", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-english-literature-q1.pdf"),
        ("2021_q2", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-english-literature-q2.pdf"),
        ("2021_q3", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-english-literature-q3.pdf"),
        ("2022_q1", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-english-literature-q1.pdf"),
        ("2022_q2", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-english-literature-q2.pdf"),
        ("2022_q3", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-english-literature-q3.pdf"),
        ("2023_set1_q1", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-english-literature-q1-set-1.pdf"),
        ("2023_set1_q2", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-english-literature-q2-set-1.pdf"),
        ("2023_set1_q3", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-english-literature-q3-set-1.pdf"),
        ("2023_set2_q1", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-english-literature-q1-set-2.pdf"),
        ("2023_set2_q2", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-english-literature-q2-set-2.pdf"),
        ("2023_set2_q3", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-english-literature-q3-set-2.pdf"),
        ("2024_set1_q1", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-english-literature-q1-set-1.pdf"),
        ("2024_set1_q2", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-english-literature-q2-set-1.pdf"),
        ("2024_set1_q3", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-english-literature-q3-set-1.pdf"),
        ("2024_set2_q1", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-english-literature-q1-set-2.pdf"),
        ("2024_set2_q2", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-english-literature-q2-set-2.pdf"),
        ("2024_set2_q3", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-english-literature-q3-set-2.pdf"),
        ("2025_set1_q1", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-english-literature-q1-set-1.pdf"),
        ("2025_set1_q2", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-english-literature-q2-set-1.pdf"),
        ("2025_set1_q3", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-english-literature-q3-set-1.pdf"),
        ("2025_set2_q1", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-english-literature-q1-set-2.pdf"),
        ("2025_set2_q2", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-english-literature-q2-set-2.pdf"),
        ("2025_set2_q3", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-english-literature-q3-set-2.pdf"),
    ],

    "ap_art_history": [
        ("2021_q1", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-art-history-q1.pdf"),
        ("2021_q2", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-art-history-q2.pdf"),
        ("2021_q3", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-art-history-q3.pdf"),
        ("2021_q4", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-art-history-q4.pdf"),
        ("2021_q5", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-art-history-q5.pdf"),
        ("2021_q6", "https://apcentral.collegeboard.org/media/pdf/ap21-apc-art-history-q6.pdf"),
        ("2022_q1", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-art-history-q1.pdf"),
        ("2022_q2", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-art-history-q2.pdf"),
        ("2022_q3", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-art-history-q3.pdf"),
        ("2022_q4", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-art-history-q4.pdf"),
        ("2022_q5", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-art-history-q5.pdf"),
        ("2022_q6", "https://apcentral.collegeboard.org/media/pdf/ap22-apc-art-history-q6.pdf"),
        ("2023_q1", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-art-history-q1.pdf"),
        ("2023_q2", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-art-history-q2.pdf"),
        ("2023_q3", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-art-history-q3.pdf"),
        ("2023_q4", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-art-history-q4.pdf"),
        ("2023_q5", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-art-history-q5.pdf"),
        ("2023_q6", "https://apcentral.collegeboard.org/media/pdf/ap23-apc-art-history-q6.pdf"),
        ("2024_q1", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-art-history-q1.pdf"),
        ("2024_q2", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-art-history-q2.pdf"),
        ("2024_q3", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-art-history-q3.pdf"),
        ("2024_q4", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-art-history-q4.pdf"),
        ("2024_q5", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-art-history-q5.pdf"),
        ("2024_q6", "https://apcentral.collegeboard.org/media/pdf/ap24-apc-art-history-q6.pdf"),
        ("2025_q1", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-art-history-q1.pdf"),
        ("2025_q2", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-art-history-q2.pdf"),
        ("2025_q3", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-art-history-q3.pdf"),
        ("2025_q4", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-art-history-q4.pdf"),
        ("2025_q5", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-art-history-q5.pdf"),
        ("2025_q6", "https://apcentral.collegeboard.org/media/pdf/ap25-apc-art-history-q6.pdf"),
    ],
}


def download_all(subjects=None):
    total = 0
    failed = []
    subjects_to_download = subjects or list(DOWNLOADS.keys())

    for subject in subjects_to_download:
        if subject not in DOWNLOADS:
            print(f"Unknown subject: {subject}")
            continue

        pdf_dir = os.path.join(BASE_DIR, "subjects", subject, "scored_sample_responses_pdf")
        os.makedirs(pdf_dir, exist_ok=True)
        entries = DOWNLOADS[subject]
        print(f"\n{'='*60}")
        print(f"Downloading {len(entries)} PDFs for {subject}")
        print(f"{'='*60}")

        for name, url in entries:
            path = os.path.join(pdf_dir, f"{name}.pdf")
            if os.path.exists(path) and os.path.getsize(path) > 1000:
                print(f"  [skip] {name} (already exists)")
                total += 1
                continue

            try:
                result = subprocess.run(
                    ["curl", "-sS", "-L", "-o", path, "-w", "%{http_code}", url],
                    capture_output=True, text=True, timeout=60
                )
                http_code = result.stdout.strip()
                if http_code == "200" and os.path.exists(path) and os.path.getsize(path) > 1000:
                    print(f"  [ok]   {name}")
                    total += 1
                else:
                    print(f"  [FAIL] {name} (HTTP {http_code})")
                    failed.append((subject, name, url, http_code))
                    if os.path.exists(path):
                        os.remove(path)
            except subprocess.TimeoutExpired:
                print(f"  [FAIL] {name} (timeout)")
                failed.append((subject, name, url, "timeout"))
            except Exception as e:
                print(f"  [FAIL] {name} ({e})")
                failed.append((subject, name, url, str(e)))

            time.sleep(0.2)

    print(f"\n{'='*60}")
    print(f"Downloaded {total} PDFs total")
    if failed:
        print(f"FAILED: {len(failed)}")
        for subj, name, url, reason in failed:
            print(f"  {subj}/{name}: {reason}")
            print(f"    {url}")
    else:
        print("All downloads succeeded!")


if __name__ == "__main__":
    subjects = sys.argv[1:] if len(sys.argv) > 1 else None
    download_all(subjects)
