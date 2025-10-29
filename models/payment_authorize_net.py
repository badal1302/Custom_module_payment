# -*- coding: utf-8 -*-

import logging
import requests
import json
from datetime import datetime
from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError

_logger = logging.getLogger(__name__)


class PaymentAuthorizeNet(models.Model):
    _name = 'payment.authorize.net'
    _description = 'Authorize.Net Payment Processing'
    _order = 'create_date desc'

    name = fields.Char('Reference', required=True, copy=False, readonly=True, default=lambda self: _('New'))
    partner_id = fields.Many2one('res.partner', string='Customer', required=True)
    amount = fields.Monetary('Amount', required=True, currency_field='currency_id')
    currency_id = fields.Many2one('res.currency', string='Currency', required=True, default=lambda self: self.env.company.currency_id)
    
    # Card information (masked for security)
    card_number_masked = fields.Char('Card Number (Masked)', readonly=True)
    card_last_four = fields.Char('Last 4 Digits', size=4, readonly=True)
    expiry_month = fields.Char('Expiry Month', size=2, readonly=True)
    expiry_year = fields.Char('Expiry Year', size=4, readonly=True)
    
    # Transaction details
    transaction_id = fields.Char('Authorize.Net Transaction ID', readonly=True)
    transaction_status = fields.Selection([
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('declined', 'Declined'),
        ('error', 'Error'),
    ], string='Status', default='pending', readonly=True)
    
    response_code = fields.Char('Response Code', readonly=True)
    response_message = fields.Text('Response Message', readonly=True)
    
    # Odoo payment record
    payment_id = fields.Many2one('account.payment', string='Odoo Payment', readonly=True)
    
    # Timestamps
    create_date = fields.Datetime('Created', readonly=True)
    processed_date = fields.Datetime('Processed', readonly=True)
    
    # Company
    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company)

    @api.model
    def create(self, vals):
        if vals.get('name', _('New')) == _('New'):
            vals['name'] = self.env['ir.sequence'].next_by_code('payment.authorize.net') or _('New')
        return super().create(vals)

    def _get_authorize_net_credentials(self):
        """Get Authorize.Net API credentials from system parameters"""
        # Get the current environment setting
        environment = self.env['ir.config_parameter'].sudo().get_param('payment_authorize_net.environment', 'sandbox')
        
        if environment == 'sandbox':
            api_login_id = self.env['ir.config_parameter'].sudo().get_param('payment_authorize_net.sandbox_api_login_id')
            transaction_key = self.env['ir.config_parameter'].sudo().get_param('payment_authorize_net.sandbox_transaction_key')
        else:
            api_login_id = self.env['ir.config_parameter'].sudo().get_param('payment_authorize_net.production_api_login_id')
            transaction_key = self.env['ir.config_parameter'].sudo().get_param('payment_authorize_net.production_transaction_key')
        
        if not api_login_id or not transaction_key:
            raise UserError(_('Authorize.Net API credentials not configured for %s environment. Please configure them in Settings.') % environment)
        
        return api_login_id, transaction_key

    def _mask_card_number(self, card_number):
        """Mask card number for display (show only last 4 digits)"""
        if not card_number or len(card_number) < 4:
            return card_number
        return '*' * (len(card_number) - 4) + card_number[-4:]

    def _format_expiry_date(self, expiry):
        """Format expiry date for Authorize.Net (MMYYYY)"""
        if not expiry or len(expiry) != 4:
            raise ValidationError(_('Expiry date must be in MMYY format'))
        
        month = expiry[:2]
        year = '20' + expiry[2:]  # Convert YY to YYYY
        
        return month, year

    def _create_authorize_net_request(self, card_number, expiry, cvv, amount, zip_code=None):
        """Create Authorize.Net API request payload"""
        api_login_id, transaction_key = self._get_authorize_net_credentials()
        month, year = self._format_expiry_date(expiry)
        
        # Create the request payload for Authorize.Net
        request_data = {
            "createTransactionRequest": {
                "merchantAuthentication": {
                    "name": api_login_id,
                    "transactionKey": transaction_key
                },
                "refId": self.name,
                "transactionRequest": {
                    "transactionType": "authCaptureTransaction",
                    "amount": str(amount),
                    "payment": {
                        "creditCard": {
                            "cardNumber": card_number,
                            "expirationDate": f"{year}-{month}",
                            "cardCode": cvv
                        }
                    },
                    "customer": {
                        "id": str(self.partner_id.id),
                        "email": self.partner_id.email or ""
                    },
                    "billTo": {
                        "firstName": self.partner_id.name.split()[0] if self.partner_id.name else "",
                        "lastName": " ".join(self.partner_id.name.split()[1:]) if len(self.partner_id.name.split()) > 1 else "",
                        "address": self.partner_id.street or "",
                        "city": self.partner_id.city or "",
                        "state": self.partner_id.state_id.name if self.partner_id.state_id else "",
                        "zip": zip_code or self.partner_id.zip or "",
                        "country": self.partner_id.country_id.name if self.partner_id.country_id else ""
                    }
                }
            }
        }
        
        return request_data

    def _send_authorize_net_request(self, request_data, use_sandbox_override=None):
        """Send request to Authorize.Net API (sandbox or production)
        
        Args:
            use_sandbox_override: If provided, use this value instead of reading from DB
        """
        # If override is provided, use it; otherwise read from database
        if use_sandbox_override is not None:
            use_sandbox = use_sandbox_override
            _logger.info(f"Using override sandbox setting: {use_sandbox}")
        else:
            # Check if we're using sandbox or production
            # config_parameter stores values as strings, so we need to check string 'True'
            use_sandbox_param = self.env['ir.config_parameter'].sudo().get_param('payment_authorize_net.use_sandbox', 'True')
            
            # Normalize the value - config_parameter saves boolean as 'True' or 'False' strings
            use_sandbox = (use_sandbox_param == 'True' or use_sandbox_param is True)
            
            _logger.info(f"Checking sandbox setting from DB: {use_sandbox_param} (parsed as: {use_sandbox})")
        
        if use_sandbox:
            url = "https://apitest.authorize.net/xml/v1/request.api"
            _logger.info("🔷 Using SANDBOX URL (test mode)")
        else:
            url = "https://api.authorize.net/xml/v1/request.api"
            _logger.info("🔴 Using PRODUCTION URL (LIVE MODE - real money)")
        headers = {
            'Content-Type': 'application/json',
            'Accept': 'application/json'
        }
        
        try:
            response = requests.post(url, json=request_data, headers=headers, timeout=30)
            response.raise_for_status()
            
            # Log the response for debugging
            _logger.info(f"Authorize.Net API response status: {response.status_code}")
            _logger.info(f"Authorize.Net API response headers: {response.headers}")
            _logger.info(f"Authorize.Net API response content: {response.text[:500]}...")
            
            # Handle UTF-8 BOM if present
            content = response.text
            if content.startswith('\ufeff'):
                content = content[1:]  # Remove BOM
                _logger.info("Removed UTF-8 BOM from response")
            
            # Try to parse as JSON
            try:
                result = response.json()
                _logger.info(f"Successfully parsed JSON response: {result}")
                return result
            except ValueError as json_error:
                _logger.warning(f"JSON parsing failed: {json_error}, trying cleaned content")
                # If JSON parsing fails, try to parse the cleaned content
                import json
                try:
                    result = json.loads(content)
                    _logger.info(f"Successfully parsed cleaned JSON: {result}")
                    return result
                except ValueError as clean_error:
                    _logger.error(f"Both JSON parsing attempts failed. Original: {json_error}, Cleaned: {clean_error}")
                    _logger.error(f"Response content: {content}")
                    raise UserError(_('Authorize.Net returned invalid JSON response. Please check your credentials and try again.'))
                
        except requests.exceptions.RequestException as e:
            _logger.error(f"Authorize.Net API request failed: {str(e)}")
            raise UserError(_('Failed to connect to Authorize.Net: %s') % str(e))
        except Exception as e:
            _logger.error(f"Authorize.Net API response parsing failed: {str(e)}")
            raise UserError(_('Failed to parse Authorize.Net response: %s') % str(e))

    def _create_odoo_payment(self, transaction_id, amount):
        """Create and post Odoo account.payment record"""
        try:
            # Get the configured payment journal
            journal_id = self.env['ir.config_parameter'].sudo().get_param('payment_authorize_net.payment_journal_id')
            
            if journal_id:
                journal = self.env['account.journal'].browse(int(journal_id))
                if not journal.exists():
                    journal = None
            
            # Fallback to Authorize.Net specific journal
            if not journal:
                journal = self.env['account.journal'].search([
                    ('type', '=', 'bank'),
                    ('company_id', '=', self.company_id.id),
                    ('name', 'ilike', 'authorize')
                ], limit=1)
            
            # Fallback to any bank journal
            if not journal:
                journal = self.env['account.journal'].search([
                    ('type', '=', 'bank'),
                    ('company_id', '=', self.company_id.id)
                ], limit=1)
            
            if not journal:
                raise UserError(_('No bank journal found for company %s. Please create a bank journal in Accounting > Configuration > Journals') % self.company_id.name)
            
            # Create payment record with minimal required fields for Odoo 18
            # Start with absolute minimum fields
            payment_vals = {
                'partner_id': self.partner_id.id,
                'amount': amount,
                'currency_id': self.currency_id.id,
                'payment_type': 'inbound',
                'partner_type': 'customer',
                'journal_id': journal.id,
            }
            
            # Try to add optional fields if they exist
            try:
                # Test if company_id field exists
                test_payment = self.env['account.payment'].new(payment_vals)
                if hasattr(test_payment, 'company_id'):
                    payment_vals['company_id'] = self.company_id.id
                if hasattr(test_payment, 'date'):
                    payment_vals['date'] = fields.Date.today()
            except Exception as e:
                _logger.warning(f"Some optional fields may not be available: {e}")
            
            # Log the payment values for debugging
            _logger.info(f"Creating payment with values: {payment_vals}")
            
            payment = self.env['account.payment'].create(payment_vals)
            _logger.info(f"Payment created successfully: {payment.id}")
            
            # Post the payment (this moves it from Draft to "In Process" state)
            payment.action_post()
            _logger.info(f"Payment posted successfully: {payment.id}")
            
            # Automatically validate the payment to move it from "In Process" to "Paid"
            # This ensures the payment is fully completed without manual intervention
            payment.action_validate()
            _logger.info(f"Payment validated automatically - moved to Paid status: {payment.id}")
            
            return payment
            
        except Exception as e:
            _logger.error(f"Failed to create Odoo payment: {str(e)}")
            _logger.error(f"Payment values were: {payment_vals if 'payment_vals' in locals() else 'Not created'}")
            raise UserError(_('Failed to create payment record: %s') % str(e))

    def process_authorize_payment(self, partner_id, amount, card_number, expiry, cvv, zip_code=None, use_sandbox=None):
        """
        Main reusable method for processing Authorize.Net payments
        
        Args:
            partner_id (int): ID of the customer partner
            amount (float): Payment amount
            card_number (str): Credit card number
            expiry (str): Card expiry in MMYY format
            cvv (str): Card security code
            zip_code (str): Billing ZIP code (use 46282 for decline testing)
            use_sandbox (bool): Override sandbox setting. If None, reads from DB
            
        Returns:
            dict: Transaction result with status and details
        """
        try:
            # Validate inputs
            if not partner_id:
                raise ValidationError(_('Partner ID is required'))
            if not amount or amount <= 0:
                raise ValidationError(_('Amount must be greater than 0'))
            if not card_number or len(card_number) < 13:
                raise ValidationError(_('Invalid card number'))
            if not expiry or len(expiry) != 4:
                raise ValidationError(_('Expiry must be in MMYY format'))
            if not cvv or len(cvv) < 3:
                raise ValidationError(_('Invalid CVV'))
            
            # Get partner
            partner = self.env['res.partner'].browse(partner_id)
            if not partner.exists():
                raise ValidationError(_('Partner not found'))
            
            # Create payment record
            payment_vals = {
                'partner_id': partner_id,
                'amount': amount,
                'card_number_masked': self._mask_card_number(card_number),
                'card_last_four': card_number[-4:],
                'expiry_month': expiry[:2],
                'expiry_year': '20' + expiry[2:],
                'company_id': self.env.company.id,
            }
            
            payment_record = self.create(payment_vals)
            
            # Create Authorize.Net request
            request_data = payment_record._create_authorize_net_request(card_number, expiry, cvv, amount, zip_code)
            
            # Send request to Authorize.Net
            response = payment_record._send_authorize_net_request(request_data, use_sandbox_override=use_sandbox)
            
            # Process response - handle both success and error responses
            _logger.info(f"Full Authorize.Net response: {response}")
            
            # Check for errors first
            if 'messages' in response and response['messages']['resultCode'] == 'Error':
                error_messages = response['messages']['message']
                error_text = error_messages[0]['text'] if isinstance(error_messages, list) else error_messages['text']
                _logger.error(f"Authorize.Net Error: {error_text}")
                
                payment_record.write({
                    'transaction_status': 'error',
                    'response_code': 'Error',
                    'response_message': error_text,
                    'processed_date': fields.Datetime.now(),
                })
                
                return {
                    'success': False,
                    'status': 'error',
                    'message': error_text,
                    'payment_record_id': payment_record.id,
                }
            
            # Process successful response
            transaction_response = response.get('transactionResponse', {})
            response_code = transaction_response.get('responseCode')
            transaction_id = transaction_response.get('transId')
            messages = transaction_response.get('messages', [])
            
            # Log the transaction details for debugging
            _logger.info(f"=== AUTHORIZE.NET RESPONSE ===")
            _logger.info(f"Response Code: {response_code}")
            _logger.info(f"Transaction ID: {transaction_id}")
            _logger.info(f"Messages: {messages}")
            _logger.info(f"Card Last 4: {card_number[-4:]}")
            _logger.info(f"Amount: {amount}")
            _logger.info(f"Customer ZIP: {self.partner_id.zip}")
            _logger.info(f"=============================")
            
            # Update payment record
            payment_record.write({
                'transaction_id': transaction_id,
                'response_code': response_code,
                'response_message': json.dumps(messages) if messages else '',
                'processed_date': fields.Datetime.now(),
            })
            
            # Check if transaction was successful
            if response_code == '1':  # Approved
                payment_record.transaction_status = 'approved'
                
                # Create Odoo payment record
                odoo_payment = payment_record._create_odoo_payment(transaction_id, amount)
                payment_record.payment_id = odoo_payment.id
                
                _logger.info(f"Payment successful: Transaction ID {transaction_id}")
                
                return {
                    'success': True,
                    'transaction_id': transaction_id,
                    'status': 'approved',
                    'message': 'Payment processed successfully',
                    'payment_record_id': payment_record.id,
                    'odoo_payment_id': odoo_payment.id,
                }
            else:
                # Handle declined transactions
                payment_record.transaction_status = 'declined'
                
                # Get decline reason from messages
                if messages:
                    error_message = messages[0].get('description', 'Payment declined')
                else:
                    error_message = f'Payment declined (Response Code: {response_code})'
                
                _logger.warning(f"Payment declined: {error_message} (Response Code: {response_code})")
                
                return {
                    'success': False,
                    'transaction_id': transaction_id,
                    'status': 'declined',
                    'message': error_message,
                    'payment_record_id': payment_record.id,
                }
                
        except Exception as e:
            _logger.error(f"Payment processing error: {str(e)}")
            
            # Update status if record exists
            if 'payment_record' in locals():
                payment_record.write({
                    'transaction_status': 'error',
                    'response_message': str(e),
                    'processed_date': fields.Datetime.now(),
                })
            
            return {
                'success': False,
                'status': 'error',
                'message': str(e),
                'payment_record_id': payment_record.id if 'payment_record' in locals() else None,
            }

    def action_view_payment(self):
        """View the created Odoo payment record"""
        self.ensure_one()
        if self.payment_id:
            return {
                'type': 'ir.actions.act_window',
                'name': _('Payment'),
                'view_mode': 'form',
                'res_model': 'account.payment',
                'res_id': self.payment_id.id,
                'target': 'current',
            }
        return False

    def action_retry_payment(self):
        """Retry a failed payment (for manual retry)"""
        self.ensure_one()
        if self.transaction_status in ['declined', 'error']:
            # Reset status for retry
            self.write({
                'transaction_status': 'pending',
                'response_code': False,
                'response_message': False,
                'processed_date': False,
            })
            return True
        return False