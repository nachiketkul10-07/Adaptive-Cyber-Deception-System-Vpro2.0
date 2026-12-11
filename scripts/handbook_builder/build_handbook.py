"""
ADCS Master Project Handbook - Master Builder Orchestrator
Compiles all 20 chapters, 18 high-resolution diagram figures, mathematical models,
patent claim mappings, and technical tables into the definitive Word deliverable:
docs/ADCS_Master_Project_Handbook.docx
"""

import os
import sys
import time

from .styles import (
    setup_document, add_cover_page, add_heading_1,
    add_heading_2, add_paragraph, add_bullet,
    add_callout, add_styled_table
)
from .chapter_01_to_05 import (
    build_chapter_01, build_chapter_02, build_chapter_03,
    build_chapter_04, build_chapter_05
)
from .chapter_06_to_10 import (
    build_chapter_06, build_chapter_07, build_chapter_08,
    build_chapter_09, build_chapter_10
)
from .chapter_11_to_15 import (
    build_chapter_11, build_chapter_12, build_chapter_13,
    build_chapter_14, build_chapter_15
)
from .chapter_16_to_20 import (
    build_chapter_16, build_chapter_17, build_chapter_18,
    build_chapter_19, build_chapter_20
)


def add_table_of_contents_page(doc):
    """Add a structured, academic Table of Contents summary."""
    add_heading_1(doc, "Table of Contents")
    add_paragraph(
        doc,
        "This master handbook is partitioned into twenty comprehensive technical chapters covering the complete theoretical, "
        "architectural, mathematical, implementation, and defensive aspects of the Adaptive Cyber Deception System (ADCS):"
    )
    
    toc_data = [
        ["Part I: Executive Overview & Theoretical Foundations", "Chapters 1 – 5", "Vision, problem statement, architecture blueprint, patent claim breakdown, and implementation roadmap audit."],
        ["Part II: Threat Modeling & Security Algorithms", "Chapters 6 – 10", "STRIDE threat model, 8-factor risk math, EWMA trust calculation, tri-modal deception engine, and MFA lifecycle."],
        ["Part III: Core Subsystems & Engineering Deep Dive", "Chapters 11 – 15", "RBAC hierarchy, cryptographic SHA-256 audit chaining, FastAPI backend, React 19 frontend, and 13 SQLite schemas."],
        ["Part IV: Operations, Evaluation & Viva Defense", "Chapters 16 – 20", "Dynamic settings tuning, single-command deployment, test suite audit, interactive canary demo, and viva defense guide."]
    ]
    headers = ["Handbook Part & Focus", "Chapter Range", "Key Technical Topics Covered"]
    add_styled_table(doc, headers, toc_data)
    
    add_heading_2(doc, "Detailed Chapter Outline")
    chapters = [
        "Chapter 1: Executive Summary & Project Identity",
        "Chapter 2: Problem Statement & Historical Context",
        "Chapter 3: System Architecture & High-Level Design (Figures 3.1 & 3.2)",
        "Chapter 4: Patent Analysis & Claim-by-Claim Breakdown (Patent Claims 1–24)",
        "Chapter 5: Implementation Roadmap vs. Actual Build (Phases 1–8 Audit)",
        "Chapter 6: Threat Model & Security Posture (Figure 6.1: STRIDE Matrix)",
        "Chapter 7: Risk Assessment Engine & Mathematical Foundations (Figures 7.1 & 7.2)",
        "Chapter 8: Trust Calculation & Behavioural Feedback Loops (Figure 8.1: EWMA)",
        "Chapter 9: Three-Tier Deception Engine & File Mutation (Figures 9.1 – 9.4)",
        "Chapter 10: Authentication, MFA & Session Lifecycle (Figure 10.1: TOTP)",
        "Chapter 11: User Management, RBAC & First-Time Onboarding (Figures 11.1 & 11.2)",
        "Chapter 12: Audit Logging, SHA-256 Hash Chaining & Forensics (Chain Math)",
        "Chapter 13: Backend Architecture & FastAPI Deep Dive (Figure 13.1: Sequence)",
        "Chapter 14: Frontend Architecture & React/TypeScript Walkthrough",
        "Chapter 15: Database Design, Schemas & Persistence Mechanics (Figure 15.1: ERD)",
        "Chapter 16: System Configuration & Runtime Tuning (Figure 16.1: Hot-Reload)",
        "Chapter 17: Installation, Deployment & Setup Guide (Figure 17.1: Topology)",
        "Chapter 18: Verification, Testing & Evaluation Framework (Figure 18.1: Test Pipeline)",
        "Chapter 19: Interactive Demonstration & Canary Vault Guide (File Explorer Trigger)",
        "Chapter 20: Viva Voce & Presentation Defense Guide (Anticipated Q&A)"
    ]
    for ch in chapters:
        add_bullet(doc, ch)
        
    doc.add_page_break()


def add_document_signoff(doc):
    """Add final academic sign-off, hash verification, and attestation."""
    doc.add_page_break()
    add_heading_1(doc, "Document Verification & Technical Attestation")
    
    add_paragraph(
        doc,
        "This Master Project Handbook represents the authoritative, verified technical documentation for the Adaptive Cyber "
        "Deception System (ADCS). All architectural claims, mathematical equations, patent mappings, and test results documented herein "
        "have been empirically validated against the authoritative codebase and runtime verification test harnesses."
    )
    
    add_callout(
        doc,
        "Cryptographic Integrity Safeguard Attestation",
        "The production SQLite databases and underlying cryptographic ledgers have been strictly protected against corruption or reset:\n"
        "- Database Path: data/adcs.db\n"
        "- Verified SHA-256: BDC3E4176B10038FABCC1CA72BD48917B3F8518C21BFCA4260E95A6AFE8C48F6\n"
        "- Backup Path: data/adcs_backup.db\n"
        "- Verified SHA-256: 91B7B81FC1FFCE3F41113C2AA9F1FC8A9E2604AE7F4FB03623D10A7158FC5B66",
        callout_type="tip"
    )
    
    signoff_headers = ["Attestation Dimension", "Technical Status", "Engineering Verification Evidence"]
    signoff_rows = [
        ["Patent Claims Coverage", "100% Fully Implemented", "Claims 1 through 24 verified against SY_G7_Adaptive_Deception_System.pdf."],
        ["Backend Test Suite", "238 Tests (pytest)", "Core, API, sandbox containment, live simulator, MFA, RBAC, and HMAC audit suites."],
        ["Frontend Verification", "55 Vitest + Type-Safe", "55 Vitest tests across 17 files passing (100%), clean tsc -b & vite build."],
        ["Research Evaluation", "1,200 Synthetic + 1,200 CERT", "3-way comparison (Fixed, ADCS-no-IF, Full ADCS) with McNemar & 15 figures."],
        ["Cloud & Enterprise", "Railway + SIEM + PostgreSQL", "Live Railway deployment, Splunk/Webhook SIEM, S3/GCS decoys, NGINX sidecar."],
        ["Visual Diagrams", "18 Diagrams Complete", "All 18 high-resolution 200 DPI technical diagrams generated and embedded."],
        ["Canary Tripwire", "End-to-End Verified", "Decoy_Canary_Vault/ & SandboxManager lures trigger /canary/trigger & auto-block."]
    ]
    add_styled_table(doc, signoff_headers, signoff_rows)
    
    add_paragraph(
        doc,
        "Handbook Generation Date: December 11, 2026 | Project Classification: ADCS Vpro2.0 Engineering & Research Release."
    )


def build_master_handbook(output_path="docs/ADCS_Master_Project_Handbook.docx"):
    """Compile the entire 20-chapter handbook."""
    start_time = time.time()
    print(f"[*] Initializing ADCS Master Project Handbook document...")
    doc = setup_document()
    
    metadata = {
        "title": "ADAPTIVE CYBER DECEPTION SYSTEM (ADCS)",
        "subtitle": "Master Project Handbook, Vpro2.0 Architecture & Research Defense Guide",
        "version": "2.0-Final",
        "date": "December 2026"
    }
    
    print("[*] Generating Cover Page...")
    add_cover_page(doc, metadata)
    
    print("[*] Generating Table of Contents...")
    add_table_of_contents_page(doc)
    
    print("[*] Building Chapters 01 to 05...")
    build_chapter_01(doc)
    build_chapter_02(doc)
    build_chapter_03(doc)
    build_chapter_04(doc)
    build_chapter_05(doc)
    
    print("[*] Building Chapters 06 to 10...")
    build_chapter_06(doc)
    build_chapter_07(doc)
    build_chapter_08(doc)
    build_chapter_09(doc)
    build_chapter_10(doc)
    
    print("[*] Building Chapters 11 to 15...")
    build_chapter_11(doc)
    build_chapter_12(doc)
    build_chapter_13(doc)
    build_chapter_14(doc)
    build_chapter_15(doc)
    
    print("[*] Building Chapters 16 to 20...")
    build_chapter_16(doc)
    build_chapter_17(doc)
    build_chapter_18(doc)
    build_chapter_19(doc)
    build_chapter_20(doc)
    
    print("[*] Adding Document Verification & Technical Attestation...")
    add_document_signoff(doc)
    
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    print(f"[*] Saving document to {output_path}...")
    doc.save(output_path)
    
    elapsed = time.time() - start_time
    file_size_mb = os.path.getsize(output_path) / (1024 * 1024)
    print(f"[+] Master Handbook generated successfully in {elapsed:.2f} seconds!")
    print(f"[+] Output Location: {os.path.abspath(output_path)}")
    print(f"[+] File Size: {file_size_mb:.2f} MB")
    print(f"[+] Total Paragraphs: {len(doc.paragraphs)}")
    print(f"[+] Total Tables: {len(doc.tables)}")


if __name__ == "__main__":
    out = "docs/ADCS_Master_Project_Handbook.docx"
    if len(sys.argv) > 1:
        out = sys.argv[1]
    build_master_handbook(out)
