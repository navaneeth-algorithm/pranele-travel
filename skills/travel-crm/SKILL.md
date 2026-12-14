---
name: travel-crm
description: How a Pranele travel agency works in this CRM - trip requests, supplier prices, quotes, packages and trips. Use for any question or task about these.
---

# Pranele travel CRM

Each travel agency sees only its own records. The records, in the order the work happens:

1. **Trip request** (CRM Deal, in the CRM at /crm/deals): the client's destination, travel dates, adults and children. Clients are Contacts; a client must tick "Agrees to messages" before the agency emails or WhatsApps them.
2. **Prices** come from three places:
   - **Rate Contract**: prices a supplier agreed for a season, typed in by the agency. Blackout dates have no price.
   - **Price Request**: the agency asks several suppliers at once. Each gets a private link and sends one sealed price (a **Supplier Offer**). The agency compares and picks one.
   - **Tour Package**: a ready-made trip with a day plan and inclusions, at a fixed price per person or priced from the supplier rates.
3. **Travel Quote**: lines of services with a cost each. The agency's margin (10% unless changed, or per line) gives the selling price. Lines can be in all options or only Budget, Standard or Premium. A new version replaces the old one; the old one is kept. The client gets the quote by email (with a PDF) or WhatsApp, and a link where they can see it and accept it.
4. When the client accepts, or the agent marks the trip request **Won**, a **Trip** is made from the agreed quote. Its place, dates and party size come from that quote, which can differ from what the trip request first asked for; that is normal. The trip has a day-by-day itinerary, which can start from a package and be sent as a PDF.

Rules:
- Never invent a price. If no contract, offer or package gives one, say so and offer to ask suppliers.
- Never show supplier costs or margins to the client.
- The travel CRM is not linked to any hotel system; rates are typed in by the agency.
