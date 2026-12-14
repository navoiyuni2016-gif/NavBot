"""Admin-only, version-checked deletion; reserve IDs so old tickets never revive."""
import workflow as w


def unlinked_candidates(db, user):
    w.need(user, ('admin',))
    return [dict(row) for row in db.execute("""
        SELECT r.id, r.version, printf('NAV-%04d', r.id) AS number
        FROM requests r LEFT JOIN tickets t ON t.id=r.ticket_id
        WHERE r.deleted_at IS NULL
          AND COALESCE(r.student_id,'')='' AND COALESCE(r.student_snapshot,'')=''
          AND (r.ticket_id IS NULL OR t.status='done')
        ORDER BY r.id DESC
    """)]


def remove(db, user, data):
    w.need(user, ('admin',))
    scope=data.get('scope')
    if scope not in (None,'unlinked'):
        raise w.Problem('Öçirish turini tekşiring')
    targets=data.get('targets')
    reason=w.text(data,'reason',1000,True)
    if (not isinstance(targets,list) or not 1<=len(targets)<=10000 or
        type(data.get('confirm_count')) is not int or data['confirm_count']!=len(targets)):
        raise w.Problem('Öçiriladigan yozuvlar sonini tasdiqlang')
    seen=set();rows=[]
    for target in targets:
        if not isinstance(target,dict) or type(target.get('id')) is not int or type(target.get('version')) is not int or target['id'] in seen:
            raise w.Problem('Ariza raqamini tekşiring')
        seen.add(target['id'])
        row=w.get_request(db,user,target['id'])
        if row['version']!=target['version']:
            raise w.Problem('Ariza özgargan. Yangilab qayta urinib köring',409)
        rows.append(row)
    if scope == 'unlinked' and seen != {row['id'] for row in unlinked_candidates(db,user)}:
        raise w.Problem('Röyxat özgargan yoki navbat faol. Yangilab qayta urinib köring',409)
    stamp=w.now()
    for row in rows:
        if row['ticket_id'] and db.execute("SELECT 1 FROM sqlite_master WHERE name='kiosk_print_jobs'").fetchone():
            db.execute("UPDATE kiosk_print_jobs SET state='cancelled',payload='{}' WHERE ticket_id=?",(row['ticket_id'],))
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='telegram_outbox'").fetchone():
            import telegram_bot
            telegram_bot.forget_request(db,row['id'])
        for table in ('attachments','notifications','history'):
            db.execute(f'DELETE FROM {table} WHERE request_id=?',(row['id'],))
        # Keep only identity/counter tombstones; erase request payload and staff/student links.
        db.execute("UPDATE requests SET deleted_at=?,student_id=NULL,student_snapshot=NULL,content='',note='',manager_id=NULL,assignee_id=NULL,department='',deadline=NULL,internal_basis='',legal_basis='',answer='',result='',unresolved_reason='',answered_at=NULL,closed_at=NULL,status='closed',updated_at=?,version=version+1 WHERE id=?",(stamp,stamp,row['id']))
        if row['ticket_id']:
            db.execute("UPDATE tickets SET status='done',operator=NULL,called=NULL WHERE id=?",(row['ticket_id'],))
    w.audit(db,user,'requests_delete',{'request_ids':sorted(seen),'count':len(rows),'reason':reason,'scope':scope or 'selected'})
    return {'deleted':len(rows)}
