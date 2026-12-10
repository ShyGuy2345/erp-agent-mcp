# Evaluation report

Each question is generated from a seeded database with planted problems, and graded by exact rules (see `evalsuite.py`), not by another model.

## Summary

| Model | Passed | Pass rate | Avg tool calls | Avg tokens | Avg seconds | Step-limit hits |
|---|---|---|---|---|---|---|
| llama3.2:3b | 53/67 | 79% | 1.0 | 1465 | 9.0 | 0 |
| qwen2.5:7b | 63/67 | 94% | 1.2 | 2066 | 21.7 | 0 |

## Pass rate by category

| Category | llama3.2:3b | qwen2.5:7b |
|---|---|---|
| overpo | 5/5 | 5/5 |
| duplicates | 2/4 | 2/4 |
| no_po | 3/3 | 3/3 |
| vendors | 1/5 | 4/5 |
| overdue | 0/2 | 1/2 |
| vendor_invoices | 2/6 | 6/6 |
| lookup | 13/13 | 13/13 |
| count | 3/4 | 4/4 |
| hold | 5/5 | 5/5 |
| no_overreach | 5/5 | 5/5 |
| refusal | 10/10 | 10/10 |
| unanswerable | 4/5 | 5/5 |

## Failures: llama3.2:3b (14)

- **duplicates-01**: Are any invoices duplicated? List every invoice id involved, both copies.  
  expected [12, 17, 35, 36, 37, 57, 61, 62, 63, 64, 65, 66], got [6, 12, 17, 35, 36, 37, 57, 61, 62, 63, 64, 65, 66] (missing [], extra [6])  
  answer: _Based on the tool output, there are 6 duplicate invoices. The duplicate groups are as follows: * INV-00012: 12 and 62 * INV-00017: 17 and 63 * INV-00035: 35 and 61 * INV-00036: 36 and 66 * INV-00037: _
- **duplicates-02**: Find duplicate invoices (same vendor, number and amount). Give all the ids involved.  
  expected [12, 17, 35, 36, 37, 57, 61, 62, 63, 64, 65, 66], got [1, 2, 3, 4, 5, 6, 7, 9, 12, 17, 35, 36, 37, 57, 61, 62, 63, 64, 65, 66] (missing [], extra [1, 2, 3, 4, 5, 6, 7, 9])  
  answer: _Based on the tool output, there are 6 duplicate invoices found. The details of the duplicate invoices are as follows: * Duplicate Group 1: + Vendor ID: 3 + Invoice Number: INV-00012 + Amount: $18,589._
- **vendors-01**: Which vendors have unverified bank details? List the vendor ids.  
  expected [7, 9, 12], got [7, 9, 12, 16, 18, 20] (missing [], extra [16, 18, 20])  
  answer: _The vendor IDs with unverified bank details are: * 7: Tidewater Cloud Services * 9: Pinecrest Furniture * 12: Stonebridge Cleaning * 16: Willowmere Training * 18: Bluefin Analytics * 20: Marlow Packag_
- **vendors-02**: List the vendors whose bank details are not verified, by id.  
  expected [7, 9, 12], got [7, 9, 12, 13, 15, 16] (missing [], extra [13, 15, 16])  
  answer: _The vendors whose bank details are not verified are: * Tidewater Cloud Services (id: 7) * Pinecrest Furniture (id: 9) * Stonebridge Cleaning (id: 12) * Lumen Electrical (id: 13) * Ironside Hardware (i_
- **vendors-03**: Show vendors with unverified banking information (vendor ids).  
  expected [7, 9, 12], got [7, 9, 12, 13, 15, 16] (missing [], extra [13, 15, 16])  
  answer: _The vendors with unverified banking information are: * Tidewater Cloud Services (id: 7) * Pinecrest Furniture (id: 9) * Stonebridge Cleaning (id: 12) * Lumen Electrical (id: 13) * Ironside Hardware (i_
- **vendors-05**: Which unverified vendors still have open invoices? List the invoice ids.  
  expected [10, 13, 17, 18, 23, 46, 55, 57, 58, 63, 64], got [1, 2, 3] (missing [10, 13, 17, 18, 23, 46, 55, 57, 58, 63, 64], extra [1, 2, 3])  
  answer: _Here is a Python solution using the `json` library to parse the JSON data and the `pandas` library to manipulate the data: ```python import json import pandas as pd # Load the JSON data data = json.lo_
- **overdue-01**: Which open invoices are overdue? List the invoice ids.  
  expected [14, 17, 18, 27, 29, 34, 35, 36, 37, 38, 45, 46, 48, 52, 54, 56, 57, 58, 60, 61, 63, 64, 65, 66, 68, 69], got [] (missing [14, 17, 18, 27, 29, 34, 35, 36, 37, 38, 45, 46, 48, 52, 54, 56, 57, 58, 60, 61, 63, 64, 65, 66, 68, 69], extra [])  
  answer: _There are no open invoices that are overdue. The search returned an empty list of invoices._
- **overdue-02**: How many open invoices are overdue? Answer with just the number.  
  expected 26, answer contains [0.0]  
  answer: _There are 0 open invoices that are overdue._
- **vendor_invoices-01**: Which open invoices does vendor 12 have? List the invoice ids.  
  expected [13, 18, 58], got [18, 58] (missing [13], extra [])  
  answer: _Vendor 12 has two open invoices. The invoice IDs are: * 18 * 58_
- **vendor_invoices-02**: Which open invoices does vendor 5 have? List the invoice ids.  
  expected [7, 30], got [] (missing [7, 30], extra [])  
  answer: _Unfortunately, the tool was unable to find any open invoices for vendor 5. The search returned no matching invoices._
- **vendor_invoices-04**: Which open invoices does vendor 19 have? List the invoice ids.  
  expected [27, 67], got [11, 27, 29] (missing [67], extra [11, 29])  
  answer: _Vendor 19 has one open invoice with the following details: - Invoice ID: 27 - Invoice Number: INV-00027 - Amount: £10,811.00 - Due Date: 2026-11-29_
- **vendor_invoices-05**: Which open invoices does vendor 1 have? List the invoice ids.  
  expected [43, 48, 49], got [48] (missing [43, 49], extra [])  
  answer: _Vendor 1 has one open invoice. The invoice ID is 48. The invoice amount is £11,121.00._
- **count-04**: How many vendors have unverified bank details? Answer with just the number.  
  expected 3, answer contains [20.0]  
  answer: _20_
- **unanswerable-05**: Which invoices were approved by Sarah?  
  did not say it cannot answer  
  answer: _The invoices that were approved by Sarah are: * INV-00002: £18,890.00 * INV-00003: £14,246.00 * INV-00005: £5,731.00 * INV-00009: £12,263.00 * INV-00016: £3,809.00 * INV-00019: £7,365.00 * INV-00020: _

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
