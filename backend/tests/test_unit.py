import pytest
from app import sale_total, branch_id


def test_sale_total():
    assert sale_total(1500,3)==4500


@pytest.mark.parametrize('qty',[0,-1,1.5,True])
def test_invalid_quantity(qty):
    with pytest.raises(ValueError):
        sale_total(1500,qty)


def test_branch():
    assert branch_id('3') == 3
    with pytest.raises(ValueError):
        branch_id(4)
