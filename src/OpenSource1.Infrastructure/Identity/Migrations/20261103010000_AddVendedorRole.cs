/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Microsoft.EntityFrameworkCore.Infrastructure;
using Microsoft.EntityFrameworkCore.Migrations;

namespace OpenSource1.Infrastructure.Identity.Migrations;

/// <summary>Provision the production sales role independently of optional demo-user seeding.</summary>
[DbContext(typeof(AppIdentityDbContext))]
[Migration("20261103010000_AddVendedorRole")]
public sealed class AddVendedorRole : Migration
{
    protected override void Up(MigrationBuilder migrationBuilder)
    {
        migrationBuilder.Sql("""
            INSERT INTO "AspNetRoles" ("Id", "Name", "NormalizedName", "ConcurrencyStamp")
            SELECT '13e3d9b8-e6ad-4a01-9b18-39e6e48d9ff7', 'Vendedor', 'VENDEDOR', '13e3d9b8-e6ad-4a01-9b18-39e6e48d9ff7'
            WHERE NOT EXISTS (SELECT 1 FROM "AspNetRoles" WHERE "NormalizedName" = 'VENDEDOR')
            ON CONFLICT ("NormalizedName") DO NOTHING;
            """);
    }

    protected override void Down(MigrationBuilder migrationBuilder)
    {
        // The role may predate this migration or already have users assigned.
        // Keep it and its memberships on rollback; never revoke existing access or delete users.
    }
}
