# -*- coding: utf-8 -*-

import logging
from odoo import models, fields, api, _
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class PaymentAuthorizeNetSettings(models.TransientModel):
    _name = 'payment.authorize.net.settings'
    _description = 'Authorize.Net Payment Settings'
    _inherit = 'res.config.settings'

    # Environment Selection
    environment = fields.Selection([
        ('sandbox', 'Sandbox (Testing)'),
        ('production', 'Production (Live)'),
    ], string='Environment', config_parameter='payment_authorize_net.environment', default='sandbox', required=True,
       help='Select the environment to use for Authorize.Net payments')
    
    # Sandbox API Credentials
    sandbox_api_login_id = fields.Char(
        string='Sandbox API Login ID',
        config_parameter='payment_authorize_net.sandbox_api_login_id',
        help='Your Authorize.Net Sandbox API Login ID'
    )
    
    sandbox_transaction_key = fields.Char(
        string='Sandbox Transaction Key',
        config_parameter='payment_authorize_net.sandbox_transaction_key',
        help='Your Authorize.Net Sandbox Transaction Key'
    )
    
    # Production API Credentials
    production_api_login_id = fields.Char(
        string='Production API Login ID',
        config_parameter='payment_authorize_net.production_api_login_id',
        help='Your Authorize.Net Production API Login ID'
    )
    
    production_transaction_key = fields.Char(
        string='Production Transaction Key',
        config_parameter='payment_authorize_net.production_transaction_key',
        help='Your Authorize.Net Production Transaction Key'
    )
    
    
    # Security Settings
    auto_create_payment = fields.Boolean(
        string='Auto Create Payment',
        config_parameter='payment_authorize_net.auto_create_payment',
        default=True,
        help='Automatically create Odoo payment records for successful transactions'
    )
    
    # Logging Settings
    enable_logging = fields.Boolean(
        string='Enable Detailed Logging',
        config_parameter='payment_authorize_net.enable_logging',
        default=True,
        help='Enable detailed logging for debugging'
    )
    
    # Journal Settings
    payment_journal_id = fields.Many2one(
        'account.journal',
        string='Payment Journal',
        config_parameter='payment_authorize_net.payment_journal_id',
        domain="[('type', '=', 'bank'), ('company_id', '=', company_id)]",
        help='Bank journal to use for Authorize.Net payments'
    )

    def set_values(self):
        """Save configuration values"""
        super().set_values()
        
        # Log the settings that are being saved
        env_display = self.environment if hasattr(self, 'environment') else 'unknown'
        _logger.info(f"💾 Saving settings - Environment: {env_display}")
        
        # Force flush to ensure the save is complete before we read back
        self.env.cr.flush()

    def _validate_credentials_with_setting(self, use_sandbox):
        """Validate Authorize.Net credentials by making a test request with a specific sandbox setting"""
        try:
            # Import here to avoid circular imports
            from .payment_authorize_net import PaymentAuthorizeNet
            
            _logger.info(f"🔍 Validating credentials with sandbox setting: {use_sandbox}")
            
            # Create a test payment record
            test_payment = self.env['payment.authorize.net'].create({
                'partner_id': self.env.user.partner_id.id,
                'amount': 0.01,  # Very small test amount
                'name': 'TEST_VALIDATION',
            })
            
            # Use ZIP code 12345 for testing (this ZIP code should approve in sandbox)
            # Authorize.Net sandbox uses ZIP code to control approve/decline behavior
            # ZIP 12345 = Approve, ZIP 46282 = Decline
            zip_code = '12345'  # This should approve in sandbox
            
            # Also update the partner's ZIP if needed for better test data
            partner = self.env.user.partner_id
            if not partner.zip:
                partner.write({'zip': zip_code})
                _logger.info(f"Updated partner ZIP to {zip_code} for testing")
            
            # Test with Authorize.Net test card that always works
            result = test_payment.process_authorize_payment(
                partner_id=self.env.user.partner_id.id,
                amount=0.01,  # Very small amount
                card_number='4111111111111111',  # Authorize.Net test Visa
                expiry='1225',  # Future date
                cvv='123',
                zip_code=zip_code,
                use_sandbox=use_sandbox  # Pass the sandbox setting to use the correct API
            )
            
            _logger.info(f"Test transaction result: {result}")
            
            # Log detailed result information
            if 'transaction_id' in result:
                _logger.info(f"✅ Got transaction ID: {result.get('transaction_id')}")
            if 'message' in result:
                _logger.info(f"📝 Transaction message: {result.get('message')}")
            if 'status' in result:
                _logger.info(f"📊 Transaction status: {result.get('status')}")
            
            # Clean up test record
            test_payment.unlink()
            
            # Return the full result dictionary
            return result
                
        except Exception as e:
            _logger.error(f"Credential validation error: {str(e)}")
            return {
                'success': False,
                'status': 'error',
                'message': str(e)
            }

    def action_test_connection(self):
        """Test connection to Authorize.Net"""
        self.ensure_one()
        
        # Check credentials based on environment
        if self.environment == 'sandbox':
            if not self.sandbox_api_login_id or not self.sandbox_transaction_key:
                return {
                    'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {
                        'title': _('Error'),
                        'message': _('Please enter sandbox API credentials first.'),
                        'type': 'warning',
                        'sticky': True,
                    }
                }
        else:
            if not self.production_api_login_id or not self.production_transaction_key:
                return {
                    'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {
                        'title': _('Error'),
                        'message': _('Please enter production API credentials first.'),
                        'type': 'warning',
                        'sticky': True,
                    }
                }
        
        # Save settings to database
        self.set_values()
        self.env.cr.flush()
        self.env.cr.commit()
        
        try:
            # Get current environment setting
            current_env = self.environment
            use_sandbox = (current_env == 'sandbox')
            
            _logger.info(f"🧪 Testing connection with environment: {current_env}, use_sandbox: {use_sandbox}")
            
            # Pass the correct sandbox setting to validation
            result_dict = self._validate_credentials_with_setting(use_sandbox)
            
            # Check if we got a transaction ID (credentials are valid even if declined)
            has_transaction_id = 'transaction_id' in result_dict and result_dict.get('transaction_id')
            is_success = result_dict.get('success', False)
            
            if is_success:
                # Payment was approved
                if use_sandbox:
                    message = _('✅ Sandbox Connection Successful!\n\nYour test credentials are working correctly. You can now process payments in test mode.')
                else:
                    message = _('✅ Production Connection Successful!\n\n⚠️ CAUTION: Your live credentials are working. Real payments will be processed!')
                
                return {
                    'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {
                        'title': _('Success'),
                        'message': message,
                        'type': 'success',
                        'sticky': False,
                    }
                }
            elif has_transaction_id:
                # Got transaction ID but payment was declined
                # This means credentials are valid but payment failed
                if use_sandbox:
                    message = _('⚠️ Sandbox Credentials Valid But Payment Declined\n\nYour sandbox credentials are working, but the test payment was declined.\n\nThis can happen in sandbox mode for various reasons.\n✅ Good news: Your API credentials are valid!\n\nTry processing a real payment in your module.')
                else:
                    message = _('⚠️ Production Credentials Valid But Payment Declined\n\nYour production credentials are working, but the test payment was declined.\n\nPlease verify:\n• You have sufficient funds\n• The card is valid\n• The amount is within your processing limits')
                
                return {
                    'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {
                        'title': _('Warning'),
                        'message': message,
                        'type': 'warning',
                        'sticky': True,
                    }
                }
            else:
                # No transaction ID - credentials or connection issue
                error_msg = result_dict.get('message', 'Unknown error')
                
                if use_sandbox:
                    message = _('❌ Sandbox Connection Failed\n\nUnable to connect to Authorize.Net sandbox.\n\nPlease verify:\n• Your sandbox API credentials are correct\n• Your internet connection is working\n• Authorize.Net sandbox is accessible\n\nError: %s') % error_msg
                else:
                    message = _('❌ Production Connection Failed\n\nUnable to connect to Authorize.Net production.\n\nPlease verify:\n• Your production API credentials are correct\n• You have a valid merchant account\n• Authorize.Net production is accessible\n\nError: %s') % error_msg
                
                return {
                    'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {
                        'title': _('Error'),
                        'message': message,
                        'type': 'danger',
                        'sticky': True,
                    }
                }
        except Exception as e:
            _logger.error(f"Test connection exception: {str(e)}")
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Error'),
                    'message': _('Connection test failed: %s\n\nPlease check your credentials and try again.') % str(e),
                    'type': 'danger',
                    'sticky': True,
                }
            }

    def action_reset_credentials(self):
        """Reset ALL API credentials (both sandbox and production)"""
        self.ensure_one()
        
        try:
            # Delete all credential parameters from database
            params_to_delete = [
                'payment_authorize_net.sandbox_api_login_id',
                'payment_authorize_net.sandbox_transaction_key',
                'payment_authorize_net.production_api_login_id',
                'payment_authorize_net.production_transaction_key',
                # Legacy parameters for backward compatibility
                'payment_authorize_net.api_login_id',
                'payment_authorize_net.transaction_key',
            ]
            
            for param_key in params_to_delete:
                param = self.env['ir.config_parameter'].sudo().search([('key', '=', param_key)])
                if param:
                    param.unlink()
            
            # Also reset the environment to sandbox
            env_param = self.env['ir.config_parameter'].sudo().search([('key', '=', 'payment_authorize_net.environment')])
            if env_param:
                env_param.value = 'sandbox'
            
            _logger.info("✅ All credentials have been reset")
            
            # Return notification and reload the window to show blank fields
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Success'),
                    'message': _('All credentials have been reset. The page will reload to show blank fields.'),
                    'type': 'success',
                    'sticky': False,
                },
                'context': {
                    'reload': True,  # Trigger page reload
                }
            }
        except Exception as e:
            _logger.error(f"Error resetting credentials: {str(e)}")
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Error'),
                    'message': _('Failed to reset credentials: %s') % str(e),
                    'type': 'danger',
                    'sticky': True,
                }
            }