/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Text.RegularExpressions;
using OpenSource1.Core.Common;

namespace OpenSource1.Application.Features.Ventas;

public static class VentaSolicitudValidator
{
    public static IReadOnlyList<Error> Validate(VentaSolicitud? request, string actor, string key)
    {
        var errors = new List<Error>();
        if (string.IsNullOrWhiteSpace(actor) || actor.Length > 128)
            errors.Add(new("venta.actor_invalido", "La identidad autenticada no es válida."));
        if (key is null || !Regex.IsMatch(key, "\\A[A-Za-z0-9._:-]{1,128}\\z", RegexOptions.CultureInvariant))
            errors.Add(new("venta.clave_invalida", "Idempotency-Key requiere de 1 a 128 caracteres ASCII: letras, números, punto, guion, dos puntos o guion bajo.", "Idempotency-Key"));
        if (request is null) { errors.Add(new("venta.request_invalida", "El cuerpo de venta es obligatorio.")); return errors; }
        if (request.ClienteId == Guid.Empty || request.ClienteFacturarAId == Guid.Empty || request.AlmacenId == Guid.Empty)
            errors.Add(new("venta.identificador_invalido", "Indique identificadores válidos.", "ClienteId"));
        if (request.Descripcion?.Trim().Length > 200)
            errors.Add(new("venta.descripcion_invalida", "La descripción admite hasta 200 caracteres.", "Descripcion"));
        if (request.Lineas is null || request.Lineas.Count is < 1 or > 1000)
            errors.Add(new("venta.lineas_invalidas", "La venta requiere de 1 a 1000 líneas.", "Lineas"));
        else for (var i = 0; i < request.Lineas.Count; i++)
        {
            var line = request.Lineas[i];
            if (line is null || line.ProductoId == Guid.Empty || line.UnidadMedidaId == Guid.Empty
                || line.Cantidad <= 0 || line.Cantidad > 999999999999.999999m || decimal.Round(line.Cantidad, 6) != line.Cantidad
                || line.DescuentoPorcentaje is < 0 or > 100
                || line.DescuentoPorcentaje is { } discount && decimal.Round(discount, 5) != discount)
                errors.Add(new("venta.linea_invalida", "Revise producto, unidad, cantidad positiva (hasta 6 decimales) y descuento de 0 a 100 (hasta 5 decimales).", $"Lineas[{i}]"));
        }
        return errors;
    }
}
