# SE 319 Group 8: Autonomous Enterprise Architecture

Final project for **SE 319 Special Topics in Software Engineering** (instructor: Önder Tombuş).  
**Group members:** Duygu Nur Sertkaya, Esma Hafif, Gamze Erkan.

The project compares how SAP (Joule), Microsoft (Copilot in Dynamics 365) and Oracle (AI for Fusion Applications) build AI agents into their ERP systems. A small simulated prototype then tests the controls the report recommends (role-based access control, intent binding, human approval, a prompt-injection guard and an audit trail) on Microsoft's AdventureWorks sample data.

## Contents

| Folder | What it holds |
| --- | --- |
| `SE319_Group8_ERP_Agent_Report/` | Final project report |
| `SE319_Group8_ERP_Agent_Prototype/` | Simulated ERP agent in Python: code, AdventureWorks data and converter, 21 unit tests, demo output (`results.txt`, `audit_log.json`) |

## Running the prototype

Python 3.10 or later, standard library only.

    cd SE319_Group8_ERP_Agent_Prototype
    python convert_adventureworks.py          # builds the dataset from the AdventureWorks tables
    python demo.py                            # runs the five scenarios
    python -m unittest discover -s tests      # runs the 21 tests

See `SE319_Group8_ERP_Agent_Prototype/README.md` for the design, the data and the control layers.

## Notes

- The prototype is a simulation: two deterministic planners stand in for a language model, and the ERP is held in memory. No real company data is used; AdventureWorks is a fictitious company, and the bank details are fictitious.
