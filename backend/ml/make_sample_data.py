"""Creates a SYNTHETIC toy dataset so the pipeline can be tested end to end.
Do NOT report results from this file. Use the real Yada et al. dataset for your analysis."""
import random
import pandas as pd

random.seed(42)
dark = [
    "Only {n} left in stock - order now", "Hurry! Offer ends in {n} minutes", "{n} people are viewing this item right now",
    "No thanks, I don't want to save money", "I'll pay full price", "Sign up to continue reading",
    "Your free trial will auto-renew at Rs {n}99 per month", "Convenience fee added at checkout",
    "Selling fast - almost sold out", "Last chance! Deal ends tonight", "Insurance added to your cart automatically",
    "To cancel, please call our support line", "Plus applicable taxes and handling fees", "Limited time offer, act now",
    "Your computer is infected, call Microsoft support", "Create an account to checkout", "Don't miss out on this deal",
]
clean = [
    "Add to cart", "Free delivery on orders above Rs {n}99", "Read our return policy", "Contact us", "Product description",
    "Customer reviews", "Home", "Track your order", "About the company", "Size guide", "Payment methods accepted",
    "Terms and conditions", "Your order has been placed", "Search for products", "Cancel your subscription anytime from settings",
    "Select a delivery address", "Mobile phones and accessories", "Frequently asked questions", "View order history",
]
rows = []
for _ in range(250):
    rows.append((random.choice(dark).format(n=random.randint(2, 9)), 1))
    rows.append((random.choice(clean).format(n=random.randint(2, 9)), 0))
pd.DataFrame(rows, columns=["text", "label"]).sample(frac=1, random_state=1).to_csv("data/sample_synthetic.csv", index=False)
print("wrote data/sample_synthetic.csv", len(rows))
