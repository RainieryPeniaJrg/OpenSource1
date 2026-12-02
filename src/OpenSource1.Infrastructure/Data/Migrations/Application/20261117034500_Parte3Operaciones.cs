/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Microsoft.EntityFrameworkCore.Infrastructure;
using Microsoft.EntityFrameworkCore.Migrations;
namespace OpenSource1.Infrastructure.Data.Migrations.Application;

// Dapper-owned operational journal: no relationship to immutable business books.
[DbContext(typeof(ApplicationDbContext))]
[Migration("20261117034500_Parte3Operaciones")]
public sealed class Parte3Operaciones : Migration
{
    protected override void Up(MigrationBuilder migrationBuilder) => migrationBuilder.Sql("""
        CREATE TABLE "IntegrationOperations" (
            "EventId" uuid PRIMARY KEY,
            "Status" varchar(16) NOT NULL DEFAULT 'pending'
                CHECK ("Status" IN ('pending','retry','dlq')),
            "RetryCount" integer NOT NULL DEFAULT 0 CHECK ("RetryCount" BETWEEN 0 AND 3),
            "ReplayCount" integer NOT NULL DEFAULT 0 CHECK ("ReplayCount" >= 0),
            "LastActor" varchar(128),
            "LastReplayAtUtc" timestamptz,
            "UpdatedAtUtc" timestamptz NOT NULL DEFAULT now()
        );
        """);
    protected override void Down(MigrationBuilder migrationBuilder) => migrationBuilder.DropTable("IntegrationOperations");
}
