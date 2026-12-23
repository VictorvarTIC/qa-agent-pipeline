"""Pluggable inputs and outputs: a TicketSource reads tickets, a CaseExporter writes cases.

Only file-based implementations ship here (no external trackers), but the interfaces keep the
pipeline independent of where tickets come from or where cases go.
"""
