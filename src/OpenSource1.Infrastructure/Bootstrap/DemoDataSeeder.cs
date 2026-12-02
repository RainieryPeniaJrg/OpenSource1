/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using MediatR;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using OpenSource1.Application.Features.DiariosInventario.Registros.Commands;
using OpenSource1.Core.Entities;
using OpenSource1.Core.Entities.Contabilidad;
using OpenSource1.Core.Entities.Inventario;
using OpenSource1.Core.Enums;
using OpenSource1.Infrastructure.Data;

namespace OpenSource1.Infrastructure.Bootstrap;

public sealed class DemoDataSeeder(ApplicationDbContext db, IServiceScopeFactory scopes, TimeProvider clock)
{
    public async Task<SeedStage> RunAsync(CancellationToken ct)
    {
        var created = 0;
        var existing = 0;
        var unit = await db.UnidadesMedida.SingleAsync(p => p.Codigo == "UND", ct);
        var category = await db.CategoriasProducto.SingleAsync(p => p.Codigo == "GENERAL", ct);
        var warehouse = await db.Almacenes.FirstAsync(p => p.EsPredeterminado, ct);
        var template = await db.PlantillasDiario.SingleAsync(p => p.Codigo == "ARTICULO", ct);
        async Task Add<T>(Guid id, T value) where T : BaseEntity
        {
            if (await db.Set<T>().IgnoreQueryFilters().AnyAsync(p => p.Id == id, ct)) { existing++; return; }
            db.Add(value);
            db.Entry(value).Property(p => p.Id).CurrentValue = id;
            created++;
        }
        await Add(SeedManifest.Terms, new TerminoPago { Codigo = "AX-DEMO-30", Descripcion = "Demo: 30 días", DiasVencimiento = 30 });
        await Add(SeedManifest.Client, new SocioNegocio { Codigo = "AX-DEMO-01", NombreComercial = "Cliente demostración AxionERP",
            Email = "cliente@demo.axion.invalid", TerminoPagoId = SeedManifest.Terms,
            GrupoNegocioId = GrupoContableIds.NegocioNacional, GrupoIvaNegocioId = GrupoContableIds.IvaNegocioItbis18,
            GrupoClienteContableId = GrupoContableIds.ClienteContableGeneral });
        await Add(SeedManifest.Product, new Producto { Codigo = "AX-DEMO-01", Nombre = "Producto demostración AxionERP",
            PrecioVenta = 100, UnidadMedidaBaseId = unit.Id, CategoriaId = category.Id,
            GrupoProductoId = GrupoContableIds.ProductoBienes, GrupoIvaProductoId = GrupoContableIds.IvaProductoItbis18,
            GrupoInventarioId = GrupoContableIds.InventarioGeneral });
        await Add(SeedManifest.Batch, new LoteDiario { Codigo = "AX-DEMO", Nombre = "Apertura demostración AxionERP", PlantillaDiarioId = template.Id });
        await db.SaveChangesAsync(ct);
        // A completed business registration is authoritative even if the subsequent journal write failed.
        if (!await db.RegistrosDiario.AnyAsync(r => r.LoteDiarioId == SeedManifest.Batch, ct))
        {
            var today = DateOnly.FromDateTime(clock.GetUtcNow().UtcDateTime);
            await Add(SeedManifest.Line, new LineaDiario { LoteDiarioId = SeedManifest.Batch, NumeroLinea = 10000,
                FechaRegistro = today, FechaDocumento = today, TipoMovimiento = TipoMovimientoInventario.AjustePositivo,
                ProductoId = SeedManifest.Product, AlmacenId = warehouse.Id, UnidadMedidaId = unit.Id,
                Cantidad = 100, CantidadPorUnidadMedida = 1, CostoUnitario = 50, ImporteCosto = 5000,
                Descripcion = "Existencias sintéticas para demostración" });
            await db.SaveChangesAsync(ct);
            // Business handlers own and dispose their transaction/session. Give the command
            // its own scope, as an HTTP request would, before writing the stage journal.
            await using var posting = scopes.CreateAsyncScope();
            var result = await posting.ServiceProvider.GetRequiredService<ISender>().Send(new PostearLoteDiarioCommand(SeedManifest.Batch), ct);
            if (result.EsFallo) throw new InvalidOperationException("demo_stock_" + string.Join(',', result.Errores.Select(e => e.Codigo)));
        }
        else existing++;
        await new SeedOperationStore(db).CompleteAsync("demo", "demo-stock", ct);
        return new("demo", created, existing);
    }
}
