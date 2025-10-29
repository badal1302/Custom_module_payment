# -*- coding: utf-8 -*-
{
    'name': 'Custom Payment Authorize.Net',
    'version': '18.0.1.0.0',
    'category': 'Accounting/Payment',
    'summary': 'Reusable Authorize.Net payment processing module for Odoo 18 Enterprise',
    'description': """
Custom Payment Authorize.Net
============================

A reusable Odoo 18 Enterprise module for processing credit card payments through Authorize.Net sandbox.

Features:
---------
* Secure API credential storage
* Manual credit card entry with masking
* Authorize.Net sandbox integration
* Automatic account.payment creation
* Reusable payment processing method
* Card data security (masked views, no full card storage)

Usage:
------
This module provides a reusable payment processing system that can be called from any other Odoo model.

Example:
--------
```python
# In your custom model
payment_service = self.env['payment.authorize.net']
result = payment_service.process_authorize_payment(
    partner_id=partner.id,
    amount=100.00,
    card_number='4111111111111111',
    expiry='1225',
    cvv='123'
)
```

Security:
---------
* API credentials stored in system parameters
* Card numbers are masked in views
* Only last 4 digits stored in database
* Secure transmission to Authorize.Net
    """,
    'author': 'Your Company',
    'website': 'https://www.yourcompany.com',
    'depends': [
        'base',
        'account',
        'payment',
    ],
    'data': [
        'security/ir.model.access.csv',
        'security/groups.xml',
        'data/system_parameters.xml',
        'views/payment_authorize_net_settings_views.xml',
        'wizard/payment_authorize_net_wizard_views.xml',
        'views/payment_authorize_net_views.xml',
    ],
    'demo': [],
    'installable': True,
    'auto_install': False,
    'application': False,
    'license': 'LGPL-3',
    'external_dependencies': {
        'python': ['requests'],
    },
}