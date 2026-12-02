/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace OpenSource1.Infrastructure.Data.Migrations.Application
{
    /// <inheritdoc />
    public partial class BorradoresEnlaceUnico : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropIndex(
                name: "IX_NotasCreditoVentaBorrador_NotaCreditoVentaNumero",
                table: "NotasCreditoVentaBorrador");

            migrationBuilder.DropIndex(
                name: "IX_FacturasVentaBorrador_FacturaVentaNumero",
                table: "FacturasVentaBorrador");

            migrationBuilder.CreateIndex(
                name: "IX_NotasCreditoVentaBorrador_NotaCreditoVentaNumero",
                table: "NotasCreditoVentaBorrador",
                column: "NotaCreditoVentaNumero",
                unique: true,
                filter: "\"NotaCreditoVentaNumero\" IS NOT NULL AND \"IsDeleted\" = false");

            migrationBuilder.CreateIndex(
                name: "IX_FacturasVentaBorrador_FacturaVentaNumero",
                table: "FacturasVentaBorrador",
                column: "FacturaVentaNumero",
                unique: true,
                filter: "\"FacturaVentaNumero\" IS NOT NULL AND \"IsDeleted\" = false");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropIndex(
                name: "IX_NotasCreditoVentaBorrador_NotaCreditoVentaNumero",
                table: "NotasCreditoVentaBorrador");

            migrationBuilder.DropIndex(
                name: "IX_FacturasVentaBorrador_FacturaVentaNumero",
                table: "FacturasVentaBorrador");

            migrationBuilder.CreateIndex(
                name: "IX_NotasCreditoVentaBorrador_NotaCreditoVentaNumero",
                table: "NotasCreditoVentaBorrador",
                column: "NotaCreditoVentaNumero");

            migrationBuilder.CreateIndex(
                name: "IX_FacturasVentaBorrador_FacturaVentaNumero",
                table: "FacturasVentaBorrador",
                column: "FacturaVentaNumero");
        }
    }
}
