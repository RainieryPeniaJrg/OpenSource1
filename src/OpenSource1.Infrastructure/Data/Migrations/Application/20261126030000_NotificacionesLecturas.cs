/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable
namespace OpenSource1.Infrastructure.Data.Migrations.Application;

public partial class NotificacionesLecturas : Migration
{
    protected override void Up(MigrationBuilder migrationBuilder)
    {
        migrationBuilder.CreateTable(
            name: "NotificacionesVentaLecturas",
            columns: table => new
            {
                UserId = table.Column<string>(type: "text", nullable: false),
                EventId = table.Column<Guid>(type: "uuid", nullable: false),
                LeidaAtUtc = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: false)
            },
            constraints: table =>
            {
                table.PrimaryKey("PK_NotificacionesVentaLecturas", x => new { x.UserId, x.EventId });
                table.ForeignKey("FK_NotificacionesVentaLecturas_NotificacionesVenta_EventId", x => x.EventId,
                    "NotificacionesVenta", "EventId", onDelete: ReferentialAction.Restrict);
            });
        migrationBuilder.CreateIndex("IX_NotificacionesVentaLecturas_EventId", "NotificacionesVentaLecturas", "EventId");
        migrationBuilder.CreateIndex("IX_NotificacionesVenta_CreatedAtUtc_EventId", "NotificacionesVenta",
            new[] { "CreatedAtUtc", "EventId" }, descending: new[] { true, true });
    }
    protected override void Down(MigrationBuilder migrationBuilder)
    {
        migrationBuilder.DropTable("NotificacionesVentaLecturas");
        migrationBuilder.DropIndex("IX_NotificacionesVenta_CreatedAtUtc_EventId", "NotificacionesVenta");
    }
}