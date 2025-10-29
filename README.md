# Custom Payment Authorize.Net - Odoo 18 Module

A reusable payment processing module for Odoo 18 Enterprise that integrates with Authorize.Net.

## 📦 Installation

1. Place module in your Odoo addons directory
2. Install from **Apps** → Search "Custom Payment Authorize.Net"
3. Configure credentials in **Settings** → **Accounting** → **Authorize.Net Settings**

## ⚙️ Configuration

### Quick Setup
1. Go to **Settings** → **Accounting** → **Authorize.Net Settings**
2. Select **Environment**: Sandbox (testing) or Production (live)
3. Enter your **API Login ID** and **Transaction Key**
4. Click **Test Connection** to verify
5. Click **Save**

### Test Cards (Sandbox Only)
- **Visa**: 4111111111111111
- **Mastercard**: 5555555555554444  
- **Expiry**: Any future date (e.g., 12/25)
- **CVV**: Any 3 digits
- **ZIP**: 12345 = Approve, 46282 = Decline

## 🚀 How to Use in Your Custom App

### Method 1: Direct Button (Simple)

Add a button to your model's form view:

```xml
<button name="process_payment" 
        string="Process Payment" 
        type="object" 
        class="btn-primary"/>
```

Add the method to your model:

```python
def process_payment(self):
    self.ensure_one()
    
    # Process payment
    result = self.env['payment.authorize.net'].process_authorize_payment(
        partner_id=self.partner_id.id,
        amount=self.amount,
        card_number='4111111111111111',  # From user input
        expiry='1225',                    # MMYY format
        cvv='123',
        zip_code='12345'
    )
    
    if result['success']:
        # Update your record
        self.write({'payment_status': 'paid'})
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Success',
                'message': f'Payment successful! Transaction: {result.get("transaction_id")}',
                'type': 'success',
            }
        }
    else:
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Payment Failed',
                'message': result.get('message'),
                'type': 'danger',
                'sticky': True,
            }
        }
```

### Method 2: Using the Built-in Wizard (Recommended)

The module includes a ready-to-use payment wizard. Just call it:

```python
def action_open_payment_wizard(self):
    return {
        'type': 'ir.actions.act_window',
        'name': 'Process Payment',
        'view_mode': 'form',
        'res_model': 'payment.authorize.net.wizard',
        'target': 'new',
        'context': {
            'default_partner_id': self.partner_id.id,
            'default_amount': self.total_amount,
        }
    }
```

Add button to XML:

```xml
<button name="action_open_payment_wizard" 
        string="Process Payment" 
        type="object" 
        class="btn-primary"/>
```

## 📋 API Method

**Method:** `process_authorize_payment()`

**Parameters:**
- `partner_id` (int): Customer partner ID
- `amount` (float): Payment amount
- `card_number` (str): Card number
- `expiry` (str): MMYY format (e.g., "1225")
- `cvv` (str): Security code
- `zip_code` (str): Billing ZIP code

**Returns:**

Success:
```python
{
    'success': True,
    'transaction_id': '60012345678',
    'status': 'approved',
    'odoo_payment_id': 456,  # Auto-created account.payment ID
}
```

Failure:
```python
{
    'success': False,
    'status': 'declined',
    'message': 'Payment declined: Insufficient funds',
}
```

## ✅ What Happens Automatically

- ✅ Payment processed through Authorize.Net
- ✅ Odoo payment record created
- ✅ Payment automatically posted (Draft → In Process → Paid)
- ✅ Journal entries created
- ✅ Transaction logged
- ✅ Card masked and secured

## 🔒 Security

- Card numbers never fully stored
- Only last 4 digits saved
- Credentials encrypted in database
- Secure API communication

## 📊 Where to Find Transactions

- **Payment Records**: Accounting → Authorize.Net Payments
- **Customer Payments**: Accounting → Customers → Payments
- **Logs**: Settings → Technical → Logging

## 🛠️ Troubleshooting

**"Credentials not configured"**
→ Go to Settings → Authorize.Net Settings → Enter credentials → Save → Test Connection

**"Connection test failed"**
→ Check API credentials, internet connection, or Authorize.Net access

**"Payment declined"**
→ Use test card 4111111111111111 with ZIP 12345 for sandbox testing

## 📝 Complete Example

```python
from odoo import models, fields, api, _

class YourModel(models.Model):
    _name = 'your.custom.model'
    _description = 'Your Custom Model'
    
    # Add payment method
    def action_process_payment(self):
        self.ensure_one()
        
        # Call Authorize.Net
        result = self.env['payment.authorize.net'].process_authorize_payment(
            partner_id=self.partner_id.id,
            amount=self.amount,
            card_number='4111111111111111',
            expiry='1225',
            cvv='123',
            zip_code=self.partner_id.zip or '12345'
        )
        
        # Handle result
        if result['success']:
            self.payment_status = 'paid'
            return {'type': 'ir.actions.client', 'tag': 'display_notification', 
                   'params': {'title': 'Success', 'message': 'Payment processed!'}}
        else:
            return {'type': 'ir.actions.client', 'tag': 'display_notification',
                   'params': {'title': 'Error', 'message': result.get('message')}}
```

## 🎯 Quick Checklist

- [ ] Install module from Apps
- [ ] Configure credentials in Settings
- [ ] Test connection with sandbox
- [ ] Add button to your custom model
- [ ] Call `process_authorize_payment()` method
- [ ] Handle success/failure responses
- [ ] Deploy to production (update credentials)

## 📄 Version

**Version**: 18.0.1.0.0  
**Category**: Accounting/Payment  
**License**: LGPL-3

---

**That's it! You now have a fully functional payment processing system that works with any custom Odoo app.** 🎉
