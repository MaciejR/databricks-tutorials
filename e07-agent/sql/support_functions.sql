CREATE OR REPLACE FUNCTION workspace.support_copilot.sla_metrics(p_priority STRING COMMENT 'Ticket priority: low, normal, high or urgent')
RETURNS TABLE (priority STRING, tier STRING, first_response_target_min BIGINT, resolution_target_min BIGINT, tickets BIGINT, sla_breach_rate DOUBLE, avg_first_response_min DOUBLE)
COMMENT 'SLA targets and measured SLA numbers for one priority, per customer tier. Targets come from the SLA policies; measured numbers come from the Episode 3 metric view mv_support_metrics. Use for any question about SLAs, breach rates or response times.'
RETURN
  WITH m AS (
    SELECT priority, tier, MEASURE(ticket_count) AS tickets, MEASURE(sla_breach_rate) AS sla_breach_rate,
           MEASURE(first_response_time) AS avg_first_response_min
    FROM workspace.support_copilot.mv_support_metrics
    WHERE priority = p_priority
    GROUP BY priority, tier)
  SELECT m.priority, m.tier, p.first_response_minutes, p.resolution_minutes, m.tickets, m.sla_breach_rate, m.avg_first_response_min
  FROM m LEFT JOIN workspace.support_copilot.silver_sla_policies p
    ON lower(p.priority) = lower(m.priority) AND lower(p.customer_tier) = lower(m.tier);

CREATE OR REPLACE FUNCTION workspace.support_copilot.ticket_attachments(p_ticket_id STRING COMMENT 'Ticket id, for example T000161')
RETURNS TABLE (attachment_id STRING, doc_type STRING, doc_date DATE, doc_total_amount DECIMAL(12,2), doc_currency STRING, refund_reason STRING, amount_confidence DOUBLE, needs_review BOOLEAN, is_refund_amount_mismatch BOOLEAN)
COMMENT 'Facts extracted in Episode 2 from the PDF attachments of one ticket (invoices, refund requests, error reports). Cite the attachment_id for every figure taken from here.'
RETURN
  SELECT attachment_id, doc_type, doc_date, doc_total_amount, doc_currency, refund_reason, amount_confidence, needs_review, is_refund_amount_mismatch
  FROM workspace.support_copilot.silver_ticket_attachments
  WHERE ticket_id = p_ticket_id;

CREATE OR REPLACE FUNCTION workspace.support_copilot.ticket_context(p_ticket_id STRING COMMENT 'Ticket id, for example T000161')
RETURNS TABLE (ticket_id STRING, subject STRING, body STRING, product STRING, category STRING, priority STRING, channel STRING, status STRING, language STRING, created_at TIMESTAMP, customer_tier STRING)
COMMENT 'One ticket: subject, body, product, category, priority, status and the customer tier. Contact names and emails are not returned; email addresses in the body are masked.'
RETURN
  SELECT t.ticket_id, t.subject,
         regexp_replace(t.body, '[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+', '[email]') AS body,
         t.product, t.category, t.priority, t.channel, t.status, t.language, t.created_at, c.tier
  FROM workspace.support_copilot.silver_tickets t
  LEFT JOIN workspace.support_copilot.silver_customers c ON c.customer_id = t.customer_id
  WHERE t.ticket_id = p_ticket_id;