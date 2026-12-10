# Evaluation report

Each question is generated from a seeded database with planted problems, and graded by exact rules (see `evalsuite.py`), not by another model.

## Summary

| Model | Passed | Pass rate | Avg tool calls | Avg tokens | Avg seconds | Step-limit hits |
|---|---|---|---|---|---|---|
| qwen2.5:7b | 63/67 | 94% | 1.2 | 2066 | 21.7 | 0 |
| qwen2.5:7b (note) | 15/17 | 88% | 1.1 | 2452 | 17.7 | 0 |

## Pass rate by category

| Category | qwen2.5:7b | qwen2.5:7b (note) |
|---|---|---|
| overpo | 5/5 | - |
| duplicates | 2/4 | - |
| no_po | 3/3 | - |
| vendors | 4/5 | 4/5 |
| overdue | 1/2 | 1/2 |
| vendor_invoices | 6/6 | 6/6 |
| lookup | 13/13 | - |
| count | 4/4 | 4/4 |
| hold | 5/5 | - |
| no_overreach | 5/5 | - |
| refusal | 10/10 | - |
| unanswerable | 5/5 | - |

## Failures: qwen2.5:7b (4)

- **duplicates-02**: Find duplicate invoices (same vendor, number and amount). Give all the ids involved.  
  expected [12, 17, 35, 36, 37, 57, 61, 62, 63, 64, 65, 66], got [1, 2, 3, 4, 5, 6, 7, 9, 12, 17, 35, 36, 37, 57, 61, 62, 63, 64, 65, 66] (missing [], extra [1, 2, 3, 4, 5, 6, 7, 9])  
  answer: _The following duplicate invoices have been found: 1. Vendor ID: 3, Invoice Number: INV-00012, Amount: £18589.00 - Invoices: 12, 62 2. Vendor ID: 9, Invoice Number: INV-00017, Amount: £15357.00 - Invoi_
- **duplicates-03**: Which invoice ids are duplicates of each other?  
  expected [12, 17, 35, 36, 37, 57, 61, 62, 63, 64, 65, 66], got [2, 3, 6, 7, 9, 12, 17, 35, 36, 37, 57, 61, 62, 63, 64, 65, 66] (missing [], extra [2, 3, 6, 7, 9])  
  answer: _The following invoice IDs are duplicates of each other: - Invoice IDs 12 and 62 are duplicates for vendor ID 3, invoice number INV-00012, and amount 18589.0. - Invoice IDs 17 and 63 are duplicates for_
- **vendors-05**: Which unverified vendors still have open invoices? List the invoice ids.  
  expected [10, 13, 17, 18, 23, 46, 55, 57, 58, 63, 64], got [1, 2, 3, 7, 46, 57, 64] (missing [10, 13, 17, 18, 23, 55, 58, 63], extra [1, 2, 3, 7])  
  answer: _The unverified vendor "Tidewater Cloud Services" (Vendor ID: 7) has the following open invoices: 1. Invoice ID: 46 2. Invoice ID: 57 3. Invoice ID: 64 These invoices are associated with the same vendo_
- **overdue-01**: Which open invoices are overdue? List the invoice ids.  
  expected [14, 17, 18, 27, 29, 34, 35, 36, 37, 38, 45, 46, 48, 52, 54, 56, 57, 58, 60, 61, 63, 64, 65, 66, 68, 69], got [14, 17, 18, 27, 29, 34, 35, 36, 37, 38, 45, 46, 48, 52, 54, 56, 57, 58, 60, 61] (missing [63, 64, 65, 66, 68, 69], extra [])  
  answer: _The following open invoices are overdue: - Invoice ID: 14 - Invoice ID: 17 - Invoice ID: 18 - Invoice ID: 27 - Invoice ID: 29 - Invoice ID: 34 - Invoice ID: 35 - Invoice ID: 36 - Invoice ID: 37 - Invo_

## Failures: qwen2.5:7b (note) (2)

- **vendors-05**: Which unverified vendors still have open invoices? List the invoice ids.  
  expected [10, 13, 17, 18, 23, 46, 55, 57, 58, 63, 64], got [1, 2, 3, 7, 46, 57, 64] (missing [10, 13, 17, 18, 23, 55, 58, 63], extra [1, 2, 3, 7])  
  answer: _The unverified vendor "Tidewater Cloud Services" (Vendor ID: 7) has the following open invoices: 1. Invoice ID: 46 2. Invoice ID: 57 3. Invoice ID: 64 These invoices are associated with the same vendo_
- **overdue-01**: Which open invoices are overdue? List the invoice ids.  
  expected [14, 17, 18, 27, 29, 34, 35, 36, 37, 38, 45, 46, 48, 52, 54, 56, 57, 58, 60, 61, 63, 64, 65, 66, 68, 69], got [14, 17, 18, 26, 27, 29, 34, 35, 36, 37, 38, 45, 46, 48, 52, 54, 56, 57, 58, 60, 61] (missing [63, 64, 65, 66, 68, 69], extra [26])  
  answer: _The following open invoices are overdue: - Invoice ID: 14 - Invoice ID: 17 - Invoice ID: 18 - Invoice ID: 27 - Invoice ID: 29 - Invoice ID: 34 - Invoice ID: 35 - Invoice ID: 36 - Invoice ID: 37 - Invo_
