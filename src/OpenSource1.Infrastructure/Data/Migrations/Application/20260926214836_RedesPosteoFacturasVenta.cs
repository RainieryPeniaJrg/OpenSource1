/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace OpenSource1.Infrastructure.Data.Migrations.Application
{
    /// <inheritdoc />
    public partial class RedesPosteoFacturasVenta : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropIndex(
                name: "IX_MovimientosCliente_TipoDocumento_NumeroDocumento",
                table: "MovimientosCliente");

            migrationBuilder.DropIndex(
                name: "IX_FacturasVenta_RegistroContableId",
                table: "FacturasVenta");

            migrationBuilder.CreateIndex(
                name: "IX_MovimientosCliente_TipoDocumento_NumeroDocumento",
                table: "MovimientosCliente",
                columns: new[] { "TipoDocumento", "NumeroDocumento" },
                unique: true);

            migrationBuilder.AddCheckConstraint(
                name: "CK_LineasFacturaVenta_MovimientoProducto",
                table: "LineasFacturaVenta",
                sql: "\"Tipo\" <> 1 OR \"MovimientoProductoId\" IS NOT NULL");

            migrationBuilder.CreateIndex(
                name: "IX_FacturasVenta_RegistroContableId",
                table: "FacturasVenta",
                column: "RegistroContableId",
                unique: true);

            migrationBuilder.AddCheckConstraint(
                name: "CK_FacturasVenta_Redondeo",
                table: "FacturasVenta",
                sql: "\"ImporteSinIva\" = ROUND(\"ImporteSinIva\", 2) AND \"ImporteIva\" = ROUND(\"ImporteIva\", 2) AND \"ImporteTotal\" = ROUND(\"ImporteTotal\", 2)");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropIndex(
                name: "IX_MovimientosCliente_TipoDocumento_NumeroDocumento",
                table: "MovimientosCliente");

            migrationBuilder.DropCheckConstraint(
                name: "CK_LineasFacturaVenta_MovimientoProducto",
                table: "LineasFacturaVenta");

            migrationBuilder.DropIndex(
                name: "IX_FacturasVenta_RegistroContableId",
                table: "FacturasVenta");

            migrationBuilder.DropCheckConstraint(
                name: "CK_FacturasVenta_Redondeo",
                table: "FacturasVenta");

            migrationBuilder.CreateIndex(
                name: "IX_MovimientosCliente_TipoDocumento_NumeroDocumento",
                table: "MovimientosCliente",
                columns: new[] { "TipoDocumento", "NumeroDocumento" });

            migrationBuilder.CreateIndex(
                name: "IX_FacturasVenta_RegistroContableId",
                table: "FacturasVenta",
                column: "RegistroContableId");
        }
    }
}
