/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Text.Json.Nodes;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.OpenApi;
using Microsoft.OpenApi;

namespace OpenSource1.Api.OpenApi;

public sealed class Parte3OpenApiTransformer : IOpenApiDocumentTransformer
{
    public Task TransformAsync(OpenApiDocument document, OpenApiDocumentTransformerContext context, CancellationToken ct)
    {
        document.Info.Title = "AxionERP API — Parte 3";
        document.Info.Version = "parte3-v1";
        document.Info.Description = "Ventas atómicas con precios del servidor e Idempotency-Key por usuario. Factura id = número legal string (máximo 20), no GUID. Fechas YYYY-MM-DD; importes decimales en DOP. El 201 confirma venta y outbox, no entrega asíncrona. Los ejemplos son ilustrativos, no recibos de ejecución.";
        document.Servers = [new OpenApiServer { Url = "/" }];
        document.Components ??= new OpenApiComponents();
        document.Components.SecuritySchemes ??= new Dictionary<string, IOpenApiSecurityScheme>();
        document.Components.SecuritySchemes["Bearer"] = new OpenApiSecurityScheme
        {
            Type = SecuritySchemeType.Http, Scheme = "bearer", BearerFormat = "JWT",
            Description = "Obtenga un JWT mediante POST /api/auth/login. No se precargan ni persisten tokens en esta documentación."
        };
        foreach (var (route, item) in document.Paths.Where(p => p.Key.StartsWith("/api/notificaciones", StringComparison.Ordinal)))
        {
            foreach (var op in item.Operations?.Values.AsEnumerable() ?? Enumerable.Empty<OpenApiOperation>())
            {
                op.Summary = route.EndsWith("/leidas", StringComparison.Ordinal)
                    ? "Marcar todas las recibidas hasta ahora"
                    : "Notificaciones recibidas y lecturas del solicitante";
                op.Description = "Requiere JWT Bearer válido con rol firmado Administrador/Supervisor y cuenta activa con rol actual permitido, comprobada en cada operación. Cuenta ausente/inactiva 401; roles insuficientes 403; fallo Identity 503. Sin lector en body/query; respuestas no-store. El masivo incluye otras páginas y filtros, usa el snapshot MVCC global de su sentencia y no reescribe la primera lectura. El feed usa un snapshot coherente por respuesta, no entre solicitudes HTTP.";
                op.Responses ??= new OpenApiResponses();
                op.Responses.TryAdd("503", new OpenApiResponse { Description = "No fue posible comprobar la autoridad actual. Sin datos ni efectos." });
                if (route == "/api/notificaciones")
                {
                    // Parsing stays after the access gate; describe the manually parsed query explicitly.
                    op.Parameters =
                    [
                        new OpenApiParameter { Name = "pagina", In = ParameterLocation.Query,
                            Schema = new OpenApiSchema { Type = JsonSchemaType.Integer, Format = "int32", Minimum = "1", Default = JsonValue.Create(1) } },
                        new OpenApiParameter { Name = "tamanoPagina", In = ParameterLocation.Query,
                            Schema = new OpenApiSchema { Type = JsonSchemaType.Integer, Format = "int32", Minimum = "1", Maximum = "100", Default = JsonValue.Create(20) } },
                        new OpenApiParameter { Name = "soloNoLeidas", In = ParameterLocation.Query,
                            Schema = new OpenApiSchema { Type = JsonSchemaType.Boolean, Default = JsonValue.Create(false) } }
                    ];
                }
            }
        }
        if (document.Paths.TryGetValue("/api/ventas", out var path) && path.Operations?.Values.SingleOrDefault() is { } sale)
        {
            sale.Summary = "Completar una venta e insertar su evento en una sola transacción";
            sale.Description = "1–1000 líneas. Precio, stock, costo y total se resuelven en el servidor. Idempotency-Key: 1–128 ASCII seguros (letras, números, . _ : -), scope por usuario/operación. Mismo contenido devuelve status/cuerpo/Location originales; contenido distinto usa 409. Un fallo de negocio no deja borrador ni consume número. Límite de cuerpo: 1 MiB. Cantidad admite hasta 6 decimales y debe respetar los decimales de su unidad; descuento 0–100 con hasta 5 decimales. Los campos extra no controlan importes.";
            if (sale.RequestBody?.Content is { } content && content.TryGetValue("application/json", out var request))
            {
                request.Examples ??= new Dictionary<string, IOpenApiExample>();
                request.Examples["ventaIlustrativa"] = new OpenApiExample
                {
                    Summary = "Ejemplo sintético, no resultado de ejecución",
                    Value = JsonNode.Parse("""
                        {"clienteId":"aa310000-0000-0000-0000-000000000001","lineas":[{"productoId":"aa310000-0000-0000-0000-000000000002","cantidad":2,"descuentoPorcentaje":0}]}
                        """)
                };
            }
            if (sale.Responses is { } responses && responses.TryGetValue("201", out var response) && response is OpenApiResponse concrete)
            {
                concrete.Headers ??= new Dictionary<string, IOpenApiHeader>();
                concrete.Headers["Location"] = new OpenApiHeader
                {
                    Description = "Ruta de la factura posteada, con número escapado como segmento URI.",
                    Schema = new OpenApiSchema { Type = JsonSchemaType.String }
                };
            }
        }
        return Task.CompletedTask;
    }
}

public sealed class Parte3AuthorizationTransformer : IOpenApiOperationTransformer
{
    public Task TransformAsync(OpenApiOperation operation, OpenApiOperationTransformerContext context, CancellationToken ct)
    {
        var metadata = context.Description.ActionDescriptor.EndpointMetadata;
        if (metadata.OfType<IAuthorizeData>().Any() && !metadata.OfType<IAllowAnonymous>().Any())
        {
            operation.Responses ??= new OpenApiResponses();
            operation.Security = [new OpenApiSecurityRequirement { [new OpenApiSecuritySchemeReference("Bearer", context.Document, null)] = [] }];
            operation.Responses.TryAdd("401", new OpenApiResponse { Description = "JWT ausente, inválido o expirado." });
            operation.Responses.TryAdd("403", new OpenApiResponse { Description = "La identidad no tiene el permiso requerido." });
        }
        return Task.CompletedTask;
    }
}
