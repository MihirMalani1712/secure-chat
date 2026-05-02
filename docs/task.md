# Phase 2 -- Partner Task List

**Your tasks**: Report PDF + PPT file
**My tasks**: Demo recording + Code PDF
**Deadline**: April 18, 2026 (20% penalty per day late)

---

## Task 1: Report PDF (8 marks)

### Source file

`docs/FinalReport.md` (997 lines, 16 sections -- fully written, ready to format)

### Steps

1. Open `docs/FinalReport.md`
2. **Fill in placeholders** -- search for `___` and replace with:
   - Group number
   - Member A name + ID
   - Member B name + ID
   - Date (April 2026)
3. **Replace text-art diagrams with images** -- the Mermaid source code for all diagrams is in `docs/mermaid_diagrams.md`. For each diagram:
   - Go to https://mermaid.live
   - Paste the code block (everything between ` ```mermaid ` and ` ``` `)
   - Click **Export PNG** (or SVG)
   - Insert the image in the report replacing the text-art version
   - Diagrams to export: **#1** (Architecture), **#4** (Auth flow), **#5** (Chat flow), **#6** (Private msg flow), **#7** (File transfer flow), **#8** (Room operations), **#9** (IPC data flow)
4. **Add screenshots** (I will send these to you from my demo recording):

   | Screenshot needed | Where it goes in report |
   |---|---|
   | Server startup terminal | Section 10 (Testing and Results) |
   | Two clients chatting | Section 10 |
   | Room create/join/leave output | Section 10 |
   | Private message exchange | Section 10 |
   | File transfer completed | Section 10 |
   | `pytest -v` green output | Section 10 |
   | Wireshark TLS capture (optional) | Section 9 (Security Architecture) |

5. **Convert to PDF** using one of:
   - VS Code extension "Markdown PDF" (right-click → Export as PDF)
   - Paste into Google Docs / Microsoft Word → Export as PDF
   - Use Pandoc: `pandoc docs/FinalReport.md -o Report.pdf`
6. **Save as**: `NP_Project_Report_<Group_Number>.pdf`

### Report structure (verify all 16 sections are present)

| # | Section | Rubric requirement it covers |
|---|---|---|
| 1 | Abstract | Abstract |
| 2 | Problem Definition | Problem Definition |
| 3 | Literature Survey | Literature Survey |
| 4 | Objectives | (supporting) |
| 5 | Requirement Specifications | Requirement Specifications |
| 6 | System Design (HLD, LLD, Wire Protocol, Thread Model, Sequence Diagrams) | HLD, LLD, Flow Diagrams |
| 7 | Implementation | (supporting) |
| 8 | IPC Mechanisms | (supporting) |
| 9 | Security Architecture | (supporting) |
| 10 | Testing and Results | Results of execution |
| 11 | Source Code | Source Code |
| 12 | Member Contributions | (supporting) |
| 13 | Challenges and Learnings | (supporting) |
| 14 | Future Improvements | (supporting) |
| 15 | Conclusion | (supporting) |
| 16 | References | References |

The rubric explicitly requires: **Abstract, Problem Definition, Literature Survey, Requirement Specifications, HLD, LLD, Flow Diagrams, Source Code, Results of execution, References**. All are covered.

---

## Task 2: PPT File (1 mark)

### Source file

`docs/PPT_Content.md` (325 lines, 15 slides -- fully written, copy into slides)

### Steps

1. Open Google Slides or PowerPoint
2. Create **15 slides** following `docs/PPT_Content.md` -- each `## Slide N:` section = one slide
3. **Fill in placeholders** -- search for `___` and replace with group number, names, IDs
4. **Insert diagram images** from Mermaid (same PNGs you exported for the report):

   | Slide | Which diagram from `mermaid_diagrams.md` |
   |---|---|
   | Slide 5 (Architecture) | Diagram #1 (System Architecture) |
   | Slide 6 (Wire Protocol) | Diagram #3 (Wire Protocol Frame) |
   | Slide 7 (IPC Mechanisms) | Diagram #9 (IPC Data Flow) |
   | Slide 8 (Security) | Diagram #4 (Authentication Flow) |
   | Slide 9 (Thread Model) | Diagram #2 (Thread Model) |
   | Slide 10 (Demo Highlights) | Diagram #7 (File Transfer Flow) |

5. Keep it clean -- use bullet points, not full paragraphs. The MD file already has concise bullet-style content.
6. **Save as**: `NP_Project_PPT_<Group_Number>.pptx`

---

## Files Reference

All files are inside the `docs/` folder:

| File | What it is | You need it for |
|---|---|---|
| `docs/FinalReport.md` | Complete report (16 sections, 997 lines) | **Report PDF** -- format and convert |
| `docs/PPT_Content.md` | Slide-by-slide content (15 slides, 325 lines) | **PPT** -- copy into slides |
| `docs/mermaid_diagrams.md` | 10 Mermaid diagram scripts | **Both** -- export PNGs from mermaid.live |
| `docs/HLD.md` | High-level design (reference) | Already included in FinalReport.md |
| `docs/LLD.md` | Low-level design (reference) | Already included in FinalReport.md |
| `docs/presentation_notes.md` | Viva Q&A prep (Phase 3) | Not needed now, but study for viva |
| `docs/Phase1_ProblemDefinition.md` | Phase 1 submission (reference) | Not needed, already incorporated |

---

## Final Assembly

Once both of us are done, we combine everything into:

```
NP_Project_Implementation_<Group_Number>/
├── NP_Project_PPT_<Group_Number>.pptx        ← you make this
├── NP_Project_Report_<Group_Number>.pdf       ← you make this
├── NP_Project_Code_<Group_Number>.pdf         ← I make this
└── Demo_Recording.mp4                         ← I make this
```

Zip as: **`NP_Project_Implementation_<Group_Number>.zip`**

---

## Quick summary

| What | Who | Source file | Output |
|---|---|---|---|
| Report PDF | **You** | `docs/FinalReport.md` + `docs/mermaid_diagrams.md` | `.pdf` |
| PPT file | **You** | `docs/PPT_Content.md` + `docs/mermaid_diagrams.md` | `.pptx` |
| Code PDF | Me | Source `.py` files | `.pdf` |
| Demo recording | Me | Live run of the app | `.mp4` |
| Final zip | Either of us | All 4 files above | `.zip` |
