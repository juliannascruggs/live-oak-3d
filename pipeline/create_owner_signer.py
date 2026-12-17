"""Provision the DesignEase signing secret in Ace's vault, never on disk."""
import asyncio
import os
import secrets
from onepassword import Client, ItemCreateParams, ItemCategory, ItemField, ItemFieldType

async def main():
    c = await Client.authenticate(os.environ['OP_SERVICE_ACCOUNT_TOKEN'], 'DesignEase owner gate', '1.0.0')
    vault, = [v for v in await c.vaults.list() if v.title == 'Ace']
    title = 'DesignEase studio session signer'
    items = [i for i in await c.items.list(vault.id) if i.title == title]
    if len(items)>1: raise RuntimeError('Duplicate signer entries')
    item = items[0] if items else await c.items.create(ItemCreateParams(vault_id=vault.id, title=title,
        category=ItemCategory.PASSWORD, fields=[ItemField(id='password',title='password',field_type=ItemFieldType.CONCEALED,value=secrets.token_hex(48))],
        notes='Server-only signing key for one-year DesignEase studio browser sessions. Rotation revokes existing sessions.'))
    ref = f'op://{vault.id}/{item.id}/password'
    if len(await c.secrets.resolve(ref))<64: raise RuntimeError('Signer length invalid')
    print(ref)

if __name__=='__main__': asyncio.run(main())
