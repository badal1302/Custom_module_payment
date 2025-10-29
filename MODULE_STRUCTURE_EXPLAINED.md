# 📁 Module Structure Explained

A simple guide to every folder and file in your payment module.

## 📂 Root Level Files

### `__init__.py`
**What it is:** Python's way of saying "this is a module"  
**Why needed:** Without this, Python doesn't know this folder is a module  
**What it does:** Loads all the other Python files when module starts

### `__manifest__.py`
**What it is:** The module's ID card  
**Why needed:** Tells Odoo everything about this module  
**What it does:** 
- Name: "Custom Payment Authorize.Net"
- Version: 18.0.1.0.0
- What other modules it needs (account, payment)
- What files to load
- Author information

### `README.md`
**What it is:** Instruction manual for developers  
**Why needed:** Helps anyone understand how to use this module  
**What it contains:** Installation steps, examples, API reference

## 📂 models/ Folder

**Purpose:** Contains the "brain" of the module - all the logic

### `__init__.py`
Loads all model files when module starts

### `payment_authorize_net.py`
**What it is:** Main payment processing model  
**Why needed:** This is where payments actually happen  
**What it does:**
- Connects to Authorize.Net API
- Processes credit card payments
- Creates Odoo payment records
- Automatically posts payments
- Stores transaction details
- Masks card numbers for security

### `payment_authorize_net_settings.py`
**What it is:** Settings/configuration model  
**Why needed:** Where admins configure API credentials  
**What it does:**
- Stores sandbox vs production mode
- Stores API credentials securely
- Provides "Test Connection" button
- Resets credentials when needed
- Saves environment selection (sandbox/production)

## 📂 views/ Folder

**Purpose:** Contains what users see in the Odoo interface

### `payment_authorize_net_views.xml`
**What it is:** Views for payment records  
**Why needed:** Defines how payment history looks  
**What it creates:**
- List view: Shows all payments in a table
- Form view: Shows payment details when you click on one
- Search view: Allows filtering/searching payments
- Menu items: Adds links under Accounting menu

### `payment_authorize_net_settings_views.xml`
**What it is:** The settings page interface  
**Why needed:** The form where you configure credentials  
**What it creates:**
- Settings form with input fields for API credentials
- Environment selector (Sandbox/Production)
- "Test Connection" button
- "Reset Credentials" button
- Help messages and instructions

## 📂 wizard/ Folder

**Purpose:** Temporary popup forms for user input

### `__init__.py`
Loads wizard files

### `payment_authorize_net_wizard.py`
**What it is:** The wizard for manual payments  
**Why needed:** Lets users enter card details and process payments  
**What it does:**
- Shows form with card number, expiry, CVV fields
- Collects customer and amount info
- Processes the payment when you click button
- Shows success/error messages

### `payment_authorize_net_wizard_views.xml`
**What it is:** The wizard's appearance  
**Why needed:** Defines what the payment form looks like  
**What it creates:**
- Form layout with input fields
- Card number field (masked with password attribute)
- Expiry month/year dropdowns
- CVV field (masked)
- ZIP code field
- Process button

## 📂 data/ Folder

**Purpose:** Stores initial/default data

### `system_parameters.xml`
**What it is:** Initial database settings  
**Why needed:** Creates the sequence for payment numbers  
**What it does:**
- Creates sequence for payment references (PAY-0001, PAY-0002, etc.)
- Sets up default parameters
- Configures default sandbox mode

## 📂 security/ Folder

**Purpose:** Controls who can access what

### `groups.xml`
**What it is:** Defines security groups  
**Why needed:** Separates users from managers  
**What it does:**
- Creates user group (can use module)
- Creates manager group (can configure settings)
- Sets different permissions for each group

### `ir.model.access.csv`
**What it is:** Access control list  
**Why needed:** Prevents unauthorized access  
**What it does:**
- Users can: read, write, create payments (but not delete)
- Managers can: do everything including delete
- Prevents regular users from changing settings
- Locks down sensitive operations

## 🎯 How Everything Works Together

```
User clicks "Process Payment"
       ↓
views/wizard → payment_authorize_net_wizard_views.xml
       ↓
models/wizard → payment_authorize_net_wizard.py
       ↓
models/main → payment_authorize_net.py (processes payment)
       ↓
✅ Payment processed! Creates record in database
       ↓
views/main → payment_authorize_net_views.xml (shows in history)
```

## 🗑️ Files NOT in This Module

**You cleaned out:**
- ❌ controllers/ - Not needed (no web endpoints)
- ❌ examples/ - Not needed (examples in README)
- ❌ Old documentation files - Not needed (one README is enough)

## 📋 Summary

| Folder/File | Purpose |
|-------------|---------|
| `__init__.py` | "Load this module" |
| `__manifest__.py` | Module information |
| `README.md` | Instructions |
| `models/` | Logic & processing |
| `views/` | User interface |
| `wizard/` | Popup forms |
| `data/` | Initial settings |
| `security/` | Access control |

**Total:** Only 13 files, all essential! 🎯

