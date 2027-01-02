# 🎛️ My controllers

> One card per controller with what is done and what is left: its buttons, its
> lights, its pads and sounds, its sampler, its DJ software mapping, each with
> the one button that opens the right tool.

📍 [Docs](../../README.md) › [End user](../README.md) › [Features](README.md) › My controllers

## Table of Contents

- [What it does](#what-it-does)
- [The lines of a card](#the-lines-of-a-card)
- [Work on one controller](#work-on-one-controller)
- [Related](#related)

## What it does

![My controllers: a card per controller with its next step](../../images/layout/my-controllers.png)

**Controller → My controllers** is the first tab of the Controller group. It starts
from your controller, not from a tool: the ones plugged in come first, then any
controller you already did something for, then the ones you add with **Add it
here**. You no longer have to know that the lights are in *Studio* and the pad
sounds in *Designer*: press the button on the line.

With nothing plugged in and nothing picked yet, the tab lists no controller:
plug yours in, or pick it in **Working on** or **Add it here**, and its card
shows up. It stays listed the next time you open the app.

On a wide window the cards sit two by two; on a narrow one, one per row.

## The lines of a card

| Line | Says | Button |
|---|---|---|
| **Buttons** | whether every button was checked on your unit | **Check it**: the guided check ([guide](profile-check.md)) |
| **Lights** | whether its lights are found, how many of them you checked on your unit ("53 of its 79 lights checked: 26 still to try"), and the scene that lights it | **Find its lights** or **Try the lights left** (the light check opens on the ones without an answer), **Create a scene** or **Open its lights**: the Studio ([guide](atelier.md)) |
| **Pads and sounds** | how many of your own sounds sit on its pads, and how many pads light up when pressed | **Put sounds on its pads** or **Open its pads**: the Designer ([guide](surface-designer.md#sounds-on-pads)) |
| **Sampler** (a controller with a grid of pads or lit buttons, such as the CMD LC-1 or a DDJ's pads) | whether its pads already play as a step sampler, and how many of its rows have a sound | **Make a sampler** or **Open the sampler**: the Designer opens on its pad grid, already set as a sampler, the grid and its settings in view ([guide](surface-designer.md)) |
| **DJ software** | the mapping file named after it (Serato) | **See the mapping** or **Open a mapping** |

A green ✓ is done, an amber ● is worth doing, a grey ○ is optional (sounds and a
DJ software mapping are never required).

## Work on one controller

At the right of the Controller tabs, **Working on** names the controller all the
tabs use ([Controller Setup](controller-setup.md#the-controller-you-work-on)). A
card's button sets it for you; **Work on it** sets it without opening a tool. The
scene is the one at the top of the window: one scene for all your controllers, the
Studio shows which controllers it covers.

In **Simple mode** (the default) the Controller group shows **My controllers**,
**Images** and **Mapping**; Setup, Studio and Designer open from the card
buttons, and all of them stay as tabs in Expert mode. Hovering a tab tells in
plain words what it is for, and the line above the tabs always says where you are
(**Controller › Mapping › By Deck**) with the same sentence.

## Related

- [Controller Setup](controller-setup.md): the profile of a controller, and the **Working on** bar
- [Startup check](startup-check.md): what is missing on what is plugged in
- [Studio](atelier.md): light scenes
- [Surface Designer](surface-designer.md): pads, functions and sounds
