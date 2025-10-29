# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError


class PaymentAuthorizeNetWizard(models.TransientModel):
    _name = 'payment.authorize.net.wizard'
    _description = 'Authorize.Net Payment Wizard'

    # Customer Information
    partner_id = fields.Many2one(
        'res.partner',
        string='Customer',
        required=True,
        help='Select the customer for this payment'
    )
    
    amount = fields.Monetary(
        string='Amount',
        required=True,
        currency_field='currency_id',
        help='Payment amount'
    )
    
    currency_id = fields.Many2one(
        'res.currency',
        string='Currency',
        required=True,
        default=lambda self: self.env.company.currency_id
    )
    
    # Card Information (masked for security)
    card_number = fields.Char(
        string='Card Number',
        required=True,
        help='Enter the credit card number'
    )
    
    expiry_month = fields.Selection([
        ('01', '01 - January'),
        ('02', '02 - February'),
        ('03', '03 - March'),
        ('04', '04 - April'),
        ('05', '05 - May'),
        ('06', '06 - June'),
        ('07', '07 - July'),
        ('08', '08 - August'),
        ('09', '09 - September'),
        ('10', '10 - October'),
        ('11', '11 - November'),
        ('12', '12 - December'),
    ], string='Expiry Month', required=True)
    
    expiry_year = fields.Selection([
        ('2024', '2024'),
        ('2025', '2025'),
        ('2026', '2026'),
        ('2027', '2027'),
        ('2028', '2028'),
        ('2029', '2029'),
        ('2030', '2030'),
    ], string='Expiry Year', required=True)
    
    cvv = fields.Char(
        string='CVV',
        required=True,
        size=4,
        help='Card security code (3-4 digits)'
    )
    
    zip_code = fields.Char(
        string='ZIP Code',
        required=True,
        size=10,
        help='Billing ZIP code (use 46282 for decline testing)',
        default='12345'
    )
    
    # Result fields
    transaction_result = fields.Text(
        string='Transaction Result',
        readonly=True
    )
    
    payment_record_id = fields.Many2one(
        'payment.authorize.net',
        string='Payment Record',
        readonly=True
    )
    
    # Company
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        required=True,
        default=lambda self: self.env.company
    )

    @api.onchange('card_number')
    def _onchange_card_number(self):
        """Validate and format card number"""
        if self.card_number:
            # Remove any non-digit characters
            self.card_number = ''.join(filter(str.isdigit, self.card_number))
            
            # Basic validation
            if len(self.card_number) < 13 or len(self.card_number) > 19:
                return {
                    'warning': {
                        'title': _('Invalid Card Number'),
                        'message': _('Card number must be between 13 and 19 digits')
                    }
                }

    @api.onchange('cvv')
    def _onchange_cvv(self):
        """Validate CVV"""
        if self.cvv:
            # Remove any non-digit characters
            self.cvv = ''.join(filter(str.isdigit, self.cvv))
            
            # Basic validation
            if len(self.cvv) < 3 or len(self.cvv) > 4:
                return {
                    'warning': {
                        'title': _('Invalid CVV'),
                        'message': _('CVV must be 3 or 4 digits')
                    }
                }

    def _validate_form(self):
        """Validate all form fields"""
        if not self.partner_id:
            raise ValidationError(_('Please select a customer'))
        
        if not self.amount or self.amount <= 0:
            raise ValidationError(_('Amount must be greater than 0'))
        
        if not self.card_number or len(self.card_number) < 13:
            raise ValidationError(_('Please enter a valid card number'))
        
        if not self.expiry_month or not self.expiry_year:
            raise ValidationError(_('Please select card expiry date'))
        
        if not self.cvv or len(self.cvv) < 3:
            raise ValidationError(_('Please enter a valid CVV'))
        
        if not self.zip_code or len(self.zip_code) < 5:
            raise ValidationError(_('Please enter a valid ZIP code'))
        
        return True

    def action_process_payment(self):
        """Process the payment through Authorize.Net"""
        self.ensure_one()
        
        try:
            # Validate form
            self._validate_form()
            
            # Format expiry date for Authorize.Net
            expiry = self.expiry_month + self.expiry_year[2:]  # MMYY format
            
            # Process payment
            payment_service = self.env['payment.authorize.net']
            result = payment_service.process_authorize_payment(
                partner_id=self.partner_id.id,
                amount=self.amount,
                card_number=self.card_number,
                expiry=expiry,
                cvv=self.cvv,
                zip_code=self.zip_code
            )
            
            # Update wizard with result
            self.write({
                'transaction_result': self._format_result_message(result),
                'payment_record_id': result.get('payment_record_id')
            })
            
            # Show result notification
            if result['success']:
                return {
                    'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {
                        'title': _('Payment Successful'),
                        'message': _('Payment processed successfully. Transaction ID: %s') % result.get('transaction_id', ''),
                        'type': 'success',
                        'sticky': False,
                    }
                }
            else:
                return {
                    'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {
                        'title': _('Payment Failed'),
                        'message': _('Payment failed: %s') % result.get('message', 'Unknown error'),
                        'type': 'danger',
                        'sticky': True,
                    }
                }
                
        except Exception as e:
            raise UserError(_('Payment processing error: %s') % str(e))

    def _format_result_message(self, result):
        """Format the transaction result message"""
        if result['success']:
            return f"""
Payment Successful!
==================
Transaction ID: {result.get('transaction_id', 'N/A')}
Status: {result.get('status', 'N/A')}
Message: {result.get('message', 'N/A')}
Payment Record ID: {result.get('payment_record_id', 'N/A')}
Odoo Payment ID: {result.get('odoo_payment_id', 'N/A')}
            """.strip()
        else:
            return f"""
Payment Failed!
==============
Status: {result.get('status', 'N/A')}
Message: {result.get('message', 'N/A')}
Payment Record ID: {result.get('payment_record_id', 'N/A')}
            """.strip()

    def action_view_payment_record(self):
        """View the created payment record"""
        self.ensure_one()
        if self.payment_record_id:
            return {
                'type': 'ir.actions.act_window',
                'name': _('Payment Record'),
                'view_mode': 'form',
                'res_model': 'payment.authorize.net',
                'res_id': self.payment_record_id.id,
                'target': 'current',
            }
        return False

    def action_reset_form(self):
        """Reset the form for a new payment"""
        self.ensure_one()
        self.write({
            'partner_id': False,
            'amount': 0.0,
            'card_number': '',
            'expiry_month': False,
            'expiry_year': False,
            'cvv': '',
            'zip_code': '12345',
            'transaction_result': '',
            'payment_record_id': False,
        })
        return {
            'type': 'ir.actions.act_window',
            'name': _('New Payment'),
            'view_mode': 'form',
            'res_model': 'payment.authorize.net.wizard',
            'res_id': self.id,
            'target': 'new',
        }