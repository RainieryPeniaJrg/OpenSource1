/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
namespace OpenSource1.Blazor.Components;

public sealed record ChartDataset(
    string Label,
    IReadOnlyList<double> Data,
    IReadOnlyList<string>? BackgroundColor = null,
    string? BorderColor = null,
    bool Fill = false,
    double Tension = 0.35);

public static class ChartPalette
{
    public static readonly string[] Colors =
    [
        "#2155d9", "#22c55e", "#f59e0b", "#ef4444", "#8b5cf6",
        "#06b6d4", "#ec4899", "#84cc16", "#f97316", "#64748b"
    ];

    public static string Pick(int index) => Colors[index % Colors.Length];
}
