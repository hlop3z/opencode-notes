from .money import split


class Invoice:
    def __init__(self, customer, lines=()):
        self.customer = customer
        self.lines = list(lines)

    def add(self, description, cents):
        self.lines.append((description, cents))
        return self

    def total(self):
        return sum(cents for _, cents in self.lines)

    def by_department(self, weights):
        names = list(weights)
        return dict(zip(names, split(self.total(), [weights[n] for n in names])))


def nightly_run(charges, standard_lines=()):
    """charges: iterable of (customer, description, cents), in any order.

    Returns {customer: Invoice}. Every invoice starts with standard_lines.
    """
    template = list(standard_lines)
    invoices = {}
    for customer, description, cents in charges:
        if customer not in invoices:
            invoices[customer] = Invoice(customer, template)
        invoices[customer].add(description, cents)
    return invoices
