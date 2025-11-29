"""
Test reconciliation logic.
Verify invoice totals match email amounts and Azure totals match portal.
"""

import pytest
import pandas as pd
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent.parent))

import importlib.util

def load_module(file_path):
    spec = importlib.util.spec_from_file_location("module", file_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

base_path = Path(__file__).parent.parent
_data_valid = load_module(base_path / 'storage' / 'data_validator.py')
DataValidator = _data_valid.DataValidator


def test_invoice_totals_reconciliation():
    """Test that invoice line totals match email amounts."""
    validator = DataValidator()
    
    # Create sample invoice data
    invoice_lines = pd.DataFrame({
        'InvoiceNumber': ['INV-001', 'INV-001', 'INV-002'],
        'TotalAmount': [100.00, 50.00, 200.00]
    })
    
    invoice_emails = [
        {'invoice_number': 'INV-001', 'amount': 150.00},
        {'invoice_number': 'INV-002', 'amount': 200.00}
    ]
    
    results = validator.validate_invoice_totals(invoice_lines, invoice_emails)
    
    assert results['passed'] == True
    assert len(results['errors']) == 0


def test_invoice_totals_mismatch():
    """Test detection of invoice total mismatches."""
    validator = DataValidator()
    
    # Create sample invoice data with mismatch
    invoice_lines = pd.DataFrame({
        'InvoiceNumber': ['INV-001', 'INV-001'],
        'TotalAmount': [100.00, 50.00]  # Total = 150
    })
    
    invoice_emails = [
        {'invoice_number': 'INV-001', 'amount': 200.00}  # Mismatch
    ]
    
    results = validator.validate_invoice_totals(invoice_lines, invoice_emails)
    
    assert results['passed'] == False
    assert len(results['errors']) > 0


def test_row_count_validation():
    """Test row count validation."""
    validator = DataValidator()
    
    # Create temporary test directory with sample files
    import tempfile
    import os
    
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create sample Excel file
        df = pd.DataFrame({
            'InvoiceNumber': ['INV-001', 'INV-002'],
            'TotalAmount': [100.00, 200.00]
        })
        df.to_excel(os.path.join(tmpdir, 'InvoiceLines.xlsx'), index=False)
        
        results = validator.validate_row_counts(tmpdir)
        
        assert 'InvoiceLines.xlsx' in results['details']
        assert results['details']['InvoiceLines.xlsx']['row_count'] == 2


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

