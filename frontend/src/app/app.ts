import { Component } from '@angular/core';
import { RouterLink, RouterOutlet } from '@angular/router';

import { MainNav } from './shared/main-nav';

@Component({
  selector: 'app-root',
  imports: [RouterOutlet, RouterLink, MainNav],
  templateUrl: './app.html',
  styleUrl: './app.scss'
})
export class App {
  readonly version = '0.4.0';
}
